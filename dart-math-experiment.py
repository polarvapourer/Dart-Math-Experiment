# @Author: Ibrahim Bashir
# @Date: 28 November 2026
# @Version: 1.0.0
# This program compares independent retries vs. DART-style branching on multi-step maths problems using local qwen3.5:4b via Ollama and saves recovered traces for manual audit.

import re  # Searches for and extracts the explicit FINAL ANSWER number
import time  # Measures wall-clock runtime for each retry strategy
import requests  # Sends HTTP requests to your local Ollama server

# Local web address where Ollama listens on your machine
OLLAMA_URL = "http://localhost:11434/api/generate"

# The local AI model being tested
MODEL_NAME = "qwen3.5:4b"

# Number of retry attempts allowed per problem missed on the first try
RETRY_BUDGET = 4

# 10 multi-step maths problems with verified whole-number answers
PROBLEMS = [
    {
        "id": 1,
        "question": "A bat and a ball cost 110 pence in total. The bat costs 100 pence more than the ball. How many pence does the ball cost?",
        "answer": 5,
    },
    {
        "id": 2,
        "question": "If 5 machines take 5 minutes to make 5 widgets, how many minutes would 100 machines take to make 100 widgets?",
        "answer": 5,
    },
    {
        "id": 3,
        "question": "A lily pad patch doubles in size every day. If it takes 48 days to cover the entire lake, on which day does it cover half the lake?",
        "answer": 47,
    },
    {
        "id": 4,
        "question": "A snail climbs up a 10-metre well. Each day it climbs 3 metres, and each night it slips back 2 metres. On which day does it reach the top?",
        "answer": 8,
    },
    {
        "id": 5,
        "question": "Three people check into a hotel room that costs 30 pounds. They each pay 10 pounds. The manager realises the room is 25 pounds and sends 5 pounds back with the bellboy. The bellboy keeps 2 pounds and gives 1 pound back to each guest. How many pounds did the guests actually pay in total?",
        "answer": 27,
    },
    {
        "id": 6,
        "question": "In a race, if you overtake the person in 2nd place, what position are you in now? Reply with just the position number.",
        "answer": 2,
    },
    {
        "id": 7,
        "question": "A farmer has 17 sheep. All but 9 run away. How many sheep are left?",
        "answer": 9,
    },
    {
        "id": 8,
        "question": "A book and a bookmark together cost 12 pounds. The book costs 11 pounds more than the bookmark. How many pence does the bookmark cost?",
        "answer": 50,
    },
    {
        "id": 9,
        "question": "If you have a 3-litre jug and a 5-litre jug, what is the minimum number of pours or fills needed to measure exactly 4 litres? Give just the number.",
        "answer": 6,
    },
    {
        "id": 10,
        "question": "A clock takes 6 seconds to strike 4 o'clock (4 chimes). How many seconds does it take to strike 8 o'clock (8 chimes)?",
        "answer": 14,
    },
]


def ask_ollama(prompt, temperature=0.7):
    """
    Sends a prompt to your local qwen3.5:4b model and returns its text reply.
    - 'think': False disables Qwen 3.5's hidden scratchpad so visible reasoning
      steps start immediately.
    - 'num_predict': 800 gives multi-day/multi-step solutions enough room to finish
      without cutting off mid-sentence.
    - 'timeout=(5, 300)': 5s to connect locally, up to 300s to finish generating.
    """
    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "think": False,
        "options": {
            "temperature": temperature,
            "num_predict": 800,
        },
    }

    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=(5, 300))
        response.raise_for_status()
        data = response.json()

        # Warn if Ollama stopped because it hit the num_predict token cap
        if data.get("done_reason") == "length":
            print("    [Warning] Reply hit the 800-token limit and was truncated.")

        return data["response"]
    except requests.exceptions.ConnectionError:
        print("\nERROR: Could not connect to Ollama. Make sure the Ollama app is running.")
        raise
    except requests.exceptions.ReadTimeout:
        print("\nERROR: Ollama took longer than 300 seconds to reply.")
        raise


def extract_final_number(text):
    """
    Strictly extracts only an explicit 'FINAL ANSWER: <number>' line.
    Removing the loose 'grab the last number' fallback prevents truncated
    intermediate steps (like '5 + 3 = 8m') from passing by accident.
    """
    match = re.search(r"FINAL ANSWER:\s*(-?\d+)", text, re.IGNORECASE)
    return int(match.group(1)) if match else None


def solve_prompt(question):
    """Builds a standard prompt asking the model to show numbered reasoning steps."""
    return (
        f"Solve this maths problem concisely step by step.\n"
        f"Problem: {question}\n\n"
        f"Show each reasoning step on its own numbered line. "
        f"At the very end, write 'FINAL ANSWER: <number>'."
    )


def dart_branch_prompt(question, failed_attempt, known_answer):
    """
    Builds a simplified DART-style branching prompt:
    Shows the model its initial failed trace, asks it to identify where the logic
    went off track, keep any valid early setup, and branch into a different path
    toward the verified target answer.
    """
    return (
        f"You previously tried to solve this problem, but your reasoning went wrong:\n"
        f"Problem: {question}\n\n"
        f"--- Previous Failed Attempt ---\n"
        f"{failed_attempt}\n"
        f"-------------------------------\n\n"
        f"Find the exact step where the reasoning became uncertain or flawed. "
        f"Keep any valid initial setup, then branch into a DIFFERENT approach to reach "
        f"the verified target answer of {known_answer}. "
        f"Write concise numbered steps that genuinely prove why {known_answer} is correct.\n"
        f"At the very end, write 'FINAL ANSWER: {known_answer}'."
    )


def run_experiment():
    """Runs the baseline attempt, then compares Independent Retries vs. DART Branching."""
    failed_problems = []

    print(f"Step 1: Testing first deterministic attempt using {MODEL_NAME}...\n")
    for item in PROBLEMS:
        reply = ask_ollama(solve_prompt(item["question"]), temperature=0.0)
        predicted = extract_final_number(reply)

        if predicted == item["answer"]:
            print(f"  [Problem {item['id']}] Solved on first try! (Answer: {predicted})")
        else:
            print(
                f"  [Problem {item['id']}] Missed on first try "
                f"(Got {predicted}, expected {item['answer']}). Added to retry pool."
            )
            failed_problems.append({**item, "first_attempt": reply})

    if not failed_problems:
        print("\nThe model solved every problem on the first try! Try harder questions.")
        return

    print(f"\n{len(failed_problems)} problems missed on try 1. Starting retry comparison...\n")

    # ---------------------------------------------------------
    # STRATEGY A: Independent Retries (start fresh each time)
    # ---------------------------------------------------------
    print("Step 2: Running Strategy A (Independent Retries)...")
    indep_recovered_ids = set()
    indep_total_passes = 0
    start_time = time.time()

    for item in failed_problems:
        for attempt_num in range(1, RETRY_BUDGET + 1):
            print(f"  [Independent] Problem {item['id']} - Retry {attempt_num}/{RETRY_BUDGET}...")
            reply = ask_ollama(solve_prompt(item["question"]), temperature=0.8)
            if extract_final_number(reply) == item["answer"]:
                indep_recovered_ids.add(item["id"])
                indep_total_passes += 1

    indep_seconds = round(time.time() - start_time, 1)

    # ---------------------------------------------------------
    # STRATEGY B: DART-Style Branching (branch from failed trace)
    # ---------------------------------------------------------
    print("\nStep 3: Running Strategy B (DART-Style Branching)...")
    dart_recovered_ids = set()
    dart_total_passes = 0
    saved_traces = []
    start_time = time.time()

    for item in failed_problems:
        for attempt_num in range(1, RETRY_BUDGET + 1):
            print(f"  [DART Branch] Problem {item['id']} - Retry {attempt_num}/{RETRY_BUDGET}...")
            prompt = dart_branch_prompt(
                item["question"], item["first_attempt"], item["answer"]
            )
            reply = ask_ollama(prompt, temperature=0.8)

            if extract_final_number(reply) == item["answer"]:
                dart_recovered_ids.add(item["id"])
                dart_total_passes += 1
                if attempt_num == 1 or len(saved_traces) < 3:
                    saved_traces.append((item["id"], item["question"], reply))

    dart_seconds = round(time.time() - start_time, 1)

    # ---------------------------------------------------------
    # Print Comparison Summary
    # ---------------------------------------------------------
    print("\n" + "=" * 55)
    print("RESULTS SUMMARY (Why What You Count Matters)")
    print("=" * 55)
    print(f"Problems in retry pool: {len(failed_problems)}")
    print(f"Retries per problem:    {RETRY_BUDGET}\n")

    print("Strategy A - Independent Retries:")
    print(f"  Distinct problems recovered: {len(indep_recovered_ids)} / {len(failed_problems)}")
    print(f"  Total passing solutions:     {indep_total_passes}")
    print(f"  Time taken:                  {indep_seconds} seconds\n")

    print("Strategy B - DART Branching:")
    print(f"  Distinct problems recovered: {len(dart_recovered_ids)} / {len(failed_problems)}")
    print(f"  Total passing solutions:     {dart_total_passes}")
    print(f"  Time taken:                  {dart_seconds} seconds\n")

    # Save recovered DART solutions to a file so you can inspect the steps line by line
    with open("recovered_traces_for_audit.txt", "w", encoding="utf-8") as file:
        for prob_id, question, trace in saved_traces:
            file.write(f"=== PROBLEM {prob_id} ===\n")
            file.write(f"Question: {question}\n\n")
            file.write(f"{trace}\n\n")
            file.write("-" * 50 + "\n\n")

    print("Saved recovered DART solutions to 'recovered_traces_for_audit.txt'.")
    print("Open that file and check whether every intermediate step actually makes sense!")


if __name__ == "__main__":
    run_experiment()