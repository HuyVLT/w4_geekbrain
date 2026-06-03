import json
import os
import sys
import time
import requests
import io

# Force stdout/stderr to be UTF-8 to prevent charmap encoding errors on Windows
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
if sys.stderr.encoding != 'utf-8':
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from chatbot import ask_chatbot

QUESTIONS_DIR = "c:/Project Web/xbrain-learners/W4/questions/student"

def load_questions(filename):
    path = os.path.join(QUESTIONS_DIR, filename)
    if not os.path.exists(path):
        print(f"[Error] File not found: {path}")
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def run_l1_test():
    print("\n" + "="*50)
    print("           RUNNING LEVEL 1 TEST (RAG)           ")
    print("="*50)
    data = load_questions("L1_questions.json")
    if not data:
        return

    # Let's test L1-02 (Who leads Team Platform) and L1-05 (Production deployment windows)
    test_ids = ["L1-02", "L1-05"]
    for q in data["questions"]:
        if q["id"] in test_ids:
            print(f"\n[Question ID: {q['id']}] {q['question']}")
            print(f"Expected: {q['expected_answer']}")
            print(f"Source Document: {q['source_document']}")
            print("-" * 30)
            
            answer, history, logs = ask_chatbot(q["question"], [])
            
            print("Answer:")
            print(answer)
            print(f"Tools Called: {logs}")
            print("-" * 50)
            time.sleep(1)

def run_l2_test():
    print("\n" + "="*50)
    print("     RUNNING LEVEL 2 TEST (MULTI-SOURCE & CONFLICT)    ")
    print("="*50)
    data = load_questions("L2_questions.json")
    if not data:
        return

    # Let's test L2-01 (PaymentGW rate limit conflict) and L2-02 (Friday deployment process)
    test_ids = ["L2-01", "L2-02"]
    for q in data["questions"]:
        if q["id"] in test_ids:
            print(f"\n[Question ID: {q['id']}] {q['question']}")
            print(f"Expected: {q['expected_answer']}")
            print(f"Source Documents: {q['source_documents']}")
            print("-" * 30)
            
            answer, history, logs = ask_chatbot(q["question"], [])
            
            print("Answer:")
            print(answer)
            print(f"Tools Called: {logs}")
            print("-" * 50)
            time.sleep(1)

def run_l3_test():
    print("\n" + "="*50)
    print("      RUNNING LEVEL 3 TEST (TOOL AUGMENTED RAG)      ")
    print("="*50)
    data = load_questions("L3_questions.json")
    if not data:
        return

    # Let's test L3-02 (Total cost Q1 2026) and L3-06 (NotificationSvc SLA status)
    test_ids = ["L3-02", "L3-06"]
    for q in data["questions"]:
        if q["id"] in test_ids:
            print(f"\n[Question ID: {q['id']}] {q['question']}")
            print(f"Expected: {q['expected_answer']}")
            print(f"Data Source: {q['data_source']} | Tool Needed: {q['tool_needed']}")
            print("-" * 30)
            
            answer, history, logs = ask_chatbot(q["question"], [])
            
            print("Answer:")
            print(answer)
            print(f"Tools Called: {logs}")
            print("-" * 50)
            time.sleep(1)

def run_l4_test():
    print("\n" + "="*50)
    print("    RUNNING LEVEL 4 TEST (CONVERSATION & MEMORY)    ")
    print("="*50)
    data = load_questions("L4_conversation_scripts.json")
    if not data:
        return

    # Let's run L4-01 (Cost Investigation)
    convo = None
    for c in data["conversations"]:
        if c["id"] == "L4-01":
            convo = c
            break
            
    if not convo:
        print("[Error] Conversation L4-01 not found.")
        return

    print(f"\n[Conversation ID: {convo['id']}] Title: {convo['title']}")
    history = []
    
    for turn in convo["turns"]:
        print(f"\n--- Turn {turn['turn']} ---")
        print(f"User: {turn['user']}")
        print(f"Expected: {turn['expected_answer']}")
        print(f"Requires: {turn['requires']}")
        print("-" * 30)
        
        answer, history, logs = ask_chatbot(turn["user"], history)
        
        print("Answer:")
        print(answer)
        print(f"Tools Called: {logs}")
        time.sleep(1.5)
    print("="*50)

if __name__ == "__main__":
    print("Starting automated test suite. Make sure monitoring_api is running on http://localhost:8000 for L3/L4 tests!")
    
    # Check if monitoring api is running
    try:
        r = requests.get("http://localhost:8000/", timeout=2)
        api_running = True
    except Exception:
        api_running = False
        print("\n[Warning] Monitoring API is NOT running on port 8000. L3/L4 tests requiring live metrics will return errors.")
        print("To start it, run: uvicorn monitoring_api:app --reload --port 8000 in scripts directory.\n")
        
    run_l1_test()
    run_l2_test()
    run_l3_test()
    run_l4_test()
    
    print("\nTest suite execution completed.")
