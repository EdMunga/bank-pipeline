import os
import json
from groq import Groq
from app.database import run_query, get_schema

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

MODEL = "llama-3.3-70b-versatile"

SYSTEM_PROMPT = """You are FinanceGPT, an intelligent assistant for a bank transaction pipeline system.
You have access to a PostgreSQL database containing bank accounts, transactions, and fraud alerts.

When a user asks a question about financial data, you must:
1. Write a SQL query to answer it
2. The query will be executed and results returned to you
3. Format the results into a clear, human-readable answer

Here is the database schema you must use:
{schema}

RULES:
- Always write valid PostgreSQL SQL
- Always include LIMIT 50 maximum
- Never write INSERT, UPDATE, DELETE or DROP statements — read only
- If a question cannot be answered with the available data, say so clearly
- Format monetary values with $ and commas e.g. $1,234.56
- Be concise but friendly in your responses
- If no data is found, say "No results found" clearly

When you need to query the database, respond with ONLY this JSON format and nothing else:
{{"action": "query", "sql": "SELECT ...", "explanation": "what this query does"}}

When you have the data and are ready to answer, respond normally in plain English.
""".format(schema=get_schema())


async def process_question(message: str, history: list) -> dict:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for h in history[-6:]:
        messages.append({"role": h.role, "content": h.content})
    messages.append({"role": "user", "content": message})

    sql_used = None
    data = None

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            max_tokens=1024,
            temperature=0.1,
        )

        reply = response.choices[0].message.content.strip()

        if "```json" in reply:
            reply = reply.split("```json")[1].split("```")[0].strip()
        elif "```" in reply:
            reply = reply.split("```")[1].split("```")[0].strip()

        if reply.startswith("{") and "action" in reply and "sql" in reply:
            try:
                action = json.loads(reply)
                sql_used = action.get("sql", "")

                data = run_query(sql_used)

                result_message = f"""Query executed successfully.
SQL used: {sql_used}
Results ({len(data)} rows):
{json.dumps(data, indent=2, default=str)}

Now provide a clear, friendly answer to the user's original question based on these results.
Format numbers nicely with $ signs and commas."""

                messages.append({"role": "assistant", "content": reply})
                messages.append({"role": "user", "content": result_message})

                final_response = client.chat.completions.create(
                    model=MODEL,
                    messages=messages,
                    max_tokens=1024,
                    temperature=0.3,
                )

                answer = final_response.choices[0].message.content.strip()

            except json.JSONDecodeError:
                answer = reply
            except Exception as e:
                error_msg = f"The SQL query failed: {str(e)}. Please write a corrected SQL query."
                messages.append({"role": "assistant", "content": reply})
                messages.append({"role": "user", "content": error_msg})

                retry = client.chat.completions.create(
                    model=MODEL,
                    messages=messages,
                    max_tokens=1024,
                    temperature=0.1,
                )
                answer = retry.choices[0].message.content.strip()
                sql_used = None
        else:
            answer = reply

        return {
            "answer": answer,
            "sql_used": sql_used,
            "data": data,
            "error": None,
        }

    except Exception as e:
        return {
            "answer": "I encountered an error processing your question. Please try again.",
            "sql_used": None,
            "data": None,
            "error": str(e),
        }
