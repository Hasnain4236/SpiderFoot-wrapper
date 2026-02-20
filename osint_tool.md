🛡️ Project: AI-OSINT Graph Investigator
Objective: Automate intelligence gathering and link analysis using a "Scout, Map, Analyze" pipeline.

🏗️ The Tech Stack
Collection: SpiderFoot CLI (The Scout)

Visualization: Neo4j Desktop + Bloom (The War Map)

Reasoning: Groq Cloud (Llama-3 70B / Mixtral-8x7b) (The Analyst)

Glue: Python 3.x (The Pipeline)

1. Setup & Installation
You don't need a heavy GPU. Everything runs on your CPU or in the cloud via API.

Bash
# 1. Install SpiderFoot
git clone https://github.com/smicallef/spiderfoot.git
cd spiderfoot && pip install -r requirements.txt

# 2. Install Neo4j Python Driver & Groq Client
pip install neo4j groq spiderfoot-neo4j
2. Step-by-Step Execution
Phase A: The Scout (SpiderFoot)
Run a "deep dive" on your target. This generates a database file (spiderfoot.db) which contains every connected email, IP, and social handle.

Bash
# Start a scan (Target can be a domain, IP, or username)
python3 sf.py -m all -s target_name.com
Phase B: The War Map (Neo4j)
To get that "dashing" intelligence look, we move the data into a Graph.

Open Neo4j Desktop and create a New Project.

Start the database and use the sfgraph tool to import:

Bash
# This pushes your SpiderFoot scan directly into Neo4j
sfgraph path/to/spiderfoot.db --uri bolt://localhost:7687 -u neo4j -p your_password
Visualization: Open Neo4j Bloom.

Apply a "Dark Mode" theme.

Set nodes to different colors based on labels (e.g., Email = Red, IP = Blue).

The Result: A glowing, interconnected web of entities.

Phase C: The Analyst (Groq AI)
Since we want the fastest inference, we use Groq. It processes ~300 tokens per second, making the analysis feel instant.

Python "Intelligence Sifter" Script:
This script grabs the most "suspicious" nodes from Neo4j and sends them to Llama-3 70B for a final report.

Python
import os
from groq import Groq
from neo4j import GraphDatabase

# 1. Configuration
GROQ_API_KEY = "your_groq_key"
NEO4J_URI = "bolt://localhost:7687"
NEO4J_AUTH = ("neo4j", "your_password")

client = Groq(api_key=GROQ_API_KEY)
driver = GraphDatabase.driver(NEO4J_URI, auth=NEO4J_AUTH)

def get_high_risk_data():
    # Cypher query to find nodes with many connections (potential 'hubs')
    query = "MATCH (n)-[r]->(m) WITH n, count(r) as connections WHERE connections > 5 RETURN n.data LIMIT 20"
    with driver.session() as session:
        result = session.run(query)
        return [record["n.data"] for record in result]

def run_ai_analysis(data):
    prompt = f"""
    SYSTEM: You are a Senior Military Intelligence Analyst.
    INPUT: The following high-connectivity nodes were found in an OSINT scan: {data}
    TASK: Analyze these entities. Identify potential 'points of failure' or hidden identities. 
    OUTPUT: A Tactical Intelligence Summary.
    """
    
    completion = client.chat.completions.create(
        model="llama3-70b-8192", # Fastest 70B model available
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2 # Keep it factual
    )
    return completion.choices[0].message.content

# Run the pipeline
intel_data = get_high_risk_data()
print("--- AI ANALYST REPORT ---")
print(run_ai_analysis(intel_data))
3. Optimizing for "Fastest Inference"
To make this work "like magic," apply these three optimizations:

JSON Pruning: Never send the full SpiderFoot JSON to the LLM. Only send the edges (the connections) and high-risk flags.

Streaming: Use the stream=True parameter in the Groq API call so the text starts appearing instantly as it's being "thought."

Fallback Logic: If Groq's Llama-3 70B hits a rate limit, the script should automatically switch to mixtral-8x7b-32768.