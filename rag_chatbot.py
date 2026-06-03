import boto3
import json

KB_ID = "EUIT8XLY2V"
REGION = "us-east-1"
MODEL_ID = "amazon.nova-lite-v1:0"

kb = boto3.client(
    "bedrock-agent-runtime",
    region_name=REGION
)

bedrock = boto3.client(
    "bedrock-runtime",
    region_name=REGION
)


def retrieve(question, k=3):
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


def ask(question):

    chunks = retrieve(question)

    context_parts = []

    for c in chunks:
        text = c["content"]["text"][:500]
        context_parts.append(text)

    context = "\n\n".join(context_parts)

    sources = []

    for c in chunks:
        filename = c["location"]["s3Location"]["uri"].split("/")[-1]

        if filename not in sources:
            sources.append(filename)

    prompt = f"""
You are a company internal assistant.

Answer ONLY from the provided context.

If the answer is not present in the context,
respond exactly:

"Không tìm thấy trong Knowledge Base."

Context:
{context}

Question:
{question}

Answer:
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

    answer = result["output"]["message"]["content"][0]["text"]

    print("\n===== ANSWER =====")
    print(answer)

    print("\n===== SOURCES =====")

    for s in sources:
        print(f"- {s}")


if __name__ == "__main__":

    while True:

        q = input("\nQuestion (exit to quit): ")

        if q.lower() == "exit":
            break

        ask(q)