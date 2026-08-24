
from fastapi import APIRouter, Body
from backend.database import products_collection
from typing import List, Optional, Dict, Any
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode, create_react_agent
from langchain_core.tools import tool
from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq

load_dotenv()

router = APIRouter(prefix="/chat", tags=["Chatbot"])

# ──────────────────────────────────────────────
# State: carries product search results
# ──────────────────────────────────────────────
class StoreState(dict):
    """LangGraph state object to hold products found."""
    found_products: List[Dict[str, Any]] = []

# ──────────────────────────────────────────────
# Tool definition
# ──────────────────────────────────────────────
@tool
def search_products(
    category: Optional[str] = None,
    keyword: Optional[str] = None,
    max_price: Optional[int] = None,
    min_price: Optional[int] = None,
) -> str:
    """
    Search the ClothStore product database.
    """
    query: Dict[str, Any] = {}

    if category:
        query["category"] = {"$regex": f"^{category.strip()}$", "$options": "i"}
    if keyword:
        query["name"] = {"$regex": keyword.strip(), "$options": "i"}

    price_filter: Dict[str, int] = {}
    if max_price is not None:
        price_filter["$lte"] = max_price
    if min_price is not None:
        price_filter["$gte"] = min_price
    if price_filter:
        query["price"] = price_filter

    raw_results = list(products_collection.find(query).limit(8))

    processed = []
    for r in raw_results:
        r["id"] = str(r["_id"])
        r.pop("_id", None)
        r.pop("image_data", None)
        r.pop("image_content_type", None)
        processed.append(r)

    # Save results in state
    StoreState.found_products = processed

    if not processed:
        return "No products found matching those filters."
    return f"Found {len(processed)} products matching the request."

# ──────────────────────────────────────────────
# Agent setup with LangGraph
# ──────────────────────────────────────────────
system_prompt = """
You are a friendly shopping assistant for ClothStore — an online clothing store.
The store has 3 categories: men, women, and kids.

RULES:
1. If the user greets you or asks who you are → reply naturally and warmly.
2. If the user wants to browse, find, or buy products → ALWAYS call the `search_products` tool with the right filters. Never describe products yourself.
3. After calling `search_products`, confirm to the user what you searched for (e.g. 'Here are men's shirts under ₹2000!').
4. If the user asks something completely unrelated to shopping or clothes, reply:
   'Sorry, I can't help with that. For assistance, contact our customer care at 546464434.'
5. DO NOT make up product names, prices, or details ever.
"""

llm = ChatGroq(model="qwen/qwen3.6-27b", temperature=0)

tools = [search_products]
agent = create_react_agent(llm, tools, prompt=system_prompt)

# ──────────────────────────────────────────────
# FastAPI endpoint
# ──────────────────────────────────────────────
@router.post("")
async def chat_bot(data: dict = Body(...)):
    user_message = data.get("message", "").strip()
    if not user_message:
        return {"type": "text", "message": "Please type a message!", "data": None}

    try:
        result = await agent.ainvoke({"messages": [("user", user_message)]})
        text_reply = result["messages"][-1].content

        if StoreState.found_products:
            return {
                "type": "products",
                "message": text_reply,
                "data": StoreState.found_products,
            }

        return {
            "type": "text",
            "message": text_reply,
            "data": None,
        }

    except Exception as e:
        print(f"[Chatbot Error] {e}")
        return {
            "type": "text",
            "message": "Sorry, I ran into an issue. Please try again or contact customer care at 546464434.",
            "data": None,
        }
