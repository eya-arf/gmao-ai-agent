from src.agent import run_agent

if __name__ == "__main__":
    print("🤖 Agent IA GMAO prêt ! Tape 'quit' pour arrêter.\n")
    while True:
        query = input("Vous: ")
        if query.lower() in ['quit', 'exit']:
            break
        print("Agent:", run_agent(query))
