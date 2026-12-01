
import vertexai
from vertexai import agent_engines

PROJECT_ID = "gcphost-team1"
LOCATION = "asia-south1"

RESOURCE_NAME = (
    "projects/868825630577/locations/asia-south1/"
    "reasoningEngines/8939055922097946624"
)

USER_ID = "lab02-test-user"

def main():
    print("Connecting to deployed Nexora HelpDesk Agent...")

    vertexai.init(
        project=PROJECT_ID,
        location=LOCATION,
    )

    remote_agent = agent_engines.get(RESOURCE_NAME)

    print("Connected successfully!")

    session = remote_agent.create_session(user_id=USER_ID)
    session_id = session["id"]

    print(f"Remote session created: {session_id}")

    prompt = (
        "I joined the Data Engineering team, but I cannot "
        "access the company's analytics project. "
        "How can I request access?"
    )

    print("\nSending test message...\n")

    for event in remote_agent.stream_query(
        user_id=USER_ID,
        session_id=session_id,
        message=prompt,
    ):
        print(event)

    print("\nRemote agent test completed.")

if __name__ == "__main__":
    main()
