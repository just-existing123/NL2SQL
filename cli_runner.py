from __future__ import annotations
import sys
import traceback
from pathlib import Path

# Ensure repo root is on sys.path so `from app...` imports work when executed from anywhere
THIS_FILE = Path(__file__).resolve()
REPO_ROOT = THIS_FILE.parent.parent  # project root (one above agent-service)
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import warnings
warnings.filterwarnings("ignore")

# Load local environment and imports
from app.config import load_environment
load_environment()

import logging
logging.getLogger("google").setLevel(logging.ERROR)
logging.getLogger("google.genai").setLevel(logging.ERROR)
logging.getLogger("langchain_google_genai").setLevel(logging.ERROR)

from app.services.schema_compiler import compile_schema_from_ddl
from app.services.pipeline_service import NL2SQLPipelineService


def main():
    try:
        # 1. The DDL Sandbox (example)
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

        validated_schema = compile_schema_from_ddl(ddl_schema)
        
        # 3. Interactive Prompt
        question = input("\nEnter your SQL question: ")

        pipeline = NL2SQLPipelineService()
        print("\nProcessing the NL2SQL conversion........\n")

        result = pipeline.run_pipeline(question=question, validated_schema=validated_schema, documentation=docs)

        if isinstance(result, dict):
            sql_output = result.get('sql')
            if sql_output:
                print("==================================================")
                print("FINAL GENERATED SQL")
                print("==================================================")
                print(sql_output)
                print("==================================================\n")
            else:
                print("Failed to generate SQL.")
                if result.get('error'):
                    print("Error:", result.get('error'))
        else:
            print(str(result))

    except Exception as e:
        if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
            print("The API key is busy due to high traffic. Please try again later.")
        else:
            print("Error while running CLI:\n")
            traceback.print_exc()
            try:
                input("Press Enter to exit...")
            except EOFError:
                pass


if __name__ == "__main__":
    main()
