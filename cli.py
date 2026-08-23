from __future__ import annotations
import sys
import traceback
from pathlib import Path

# Ensure repo root is on sys.path so `from app...` imports work when executed from anywhere
THIS_FILE = Path(__file__).resolve()
REPO_ROOT = THIS_FILE.parent.parent  # project root (one above agent-service)
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Load environment variables
from app.config import load_environment
load_environment()

from app.services.schema_compiler import compile_schema_from_ddl
from app.services.pipeline_service import NL2SQLPipelineService

def main():
    # 1. The DDL Sandbox
    ddl_schema = """
    CREATE TABLE customers (
        id BIGINT PRIMARY KEY,
        full_name VARCHAR(255) NOT NULL,
        acct_stat_cd VARCHAR(10)
    );
    CREATE TABLE purchases (
        receipt_id BIGINT PRIMARY KEY,
        buyer_id BIGINT NOT NULL,
        checkout_total DECIMAL(10,2),
        CONSTRAINT fk_buyer FOREIGN KEY (buyer_id) REFERENCES customers(id)
    );
    """
    
    # 2. Business Logic Docs
    docs = "Data Dictionary: 'acct_stat_cd' in customers means Account Status. 'A' means Active. A 'whale' customer is anyone with a checkout_total > 5000."

    print("\n🚀 [1/3] Compiling DDL using C++ Metadata Service...")
    compiled_schema = compile_schema_from_ddl(ddl_schema)
    print("✅ Schema Compiled!")

    # 3. Interactive Prompt
    question = input("\n💬 Enter your SQL question: ")

    initial_state = {
        "question": question,
        "schema": compiled_schema,
        "documentation": docs,
        "generated_sql": "",
        "error_trace": None,
        "retry_count": 0
    }

    print("\n🧠 [2/3] Running LangGraph Actor-Evaluator State Machine...")
    final_state = run_pipeline(initial_state)

    print("\n==================================================")
    print("🎉 [3/3] FINAL GENERATED SQL")
    print("==================================================")
    # run_pipeline returned the top-level dict with key 'sql'
    print(final_state.get('sql'))
    print("==================================================\n")

if __name__ == "__main__":
    main()