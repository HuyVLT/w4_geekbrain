import boto3
import json

KB_ID = "EUIT8XLY2V"
REGION = "us-east-1"

kb = boto3.client(
    "bedrock-agent-runtime",
    region_name=REGION
)

bedrock = boto3.client(
    "bedrock-runtime",
    region_name=REGION
)

MODEL_ID = "amazon.nova-lite-v1:0"


def retrieve(question, k=5):
    response = kb.retrieve(
        knowledgeBaseId=KB_ID,
        retrievalQuery={
            "text": question
        },
        retrievalConfiguration={
            "vectorSearchConfiguration": {
                "numberOfResults": k
            }
        }
    )

    return response["retrievalResults"]


def answer_l1(question):

    chunks = retrieve(question)

    context = "\n\n".join([
        c["content"]["text"]
        for c in chunks
    ])

    prompt = f"""
Answer ONLY using the provided context.

Context:
{context}

Question:
{question}

Include source document names.
"""

    response = bedrock.invoke_model(
        modelId=MODEL_ID,
        body=json.dumps({
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "text": prompt
                        }
                    ]
                }
            ]
        })
    )

    result = json.loads(
        response["body"].read()
    )

    print(json.dumps(result, indent=2))


if __name__ == "__main__":

    answer_l1(
        "Who leads Team Platform and what services do they own?"
    )