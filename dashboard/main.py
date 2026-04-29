from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import sys
from pathlib import Path
import datetime

# Add parent directory to path to import db
sys.path.append(str(Path(__file__).parent.parent))
from db.mongo import db
from services.chat_service import process_message

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatMessage(BaseModel):
    user_id: str
    message: str
    user_name: str = "User"

@app.post("/api/chat")
async def chat_endpoint(payload: ChatMessage):
    response = process_message(payload.user_id, payload.message, payload.user_name)
    return response

app.mount("/static", StaticFiles(directory="dashboard/static"), name="static")
templates = Jinja2Templates(directory="dashboard/templates")

@app.get("/", response_class=HTMLResponse)
async def read_item(request: Request):
    total_users = db.users.count_documents({})
    total_reports = db.reports.count_documents({})
    open_reports = db.reports.count_documents({"status": "Open"})
    
    raw_reports = list(db.reports.find().sort("timestamp", -1).limit(20))
    recent_reports = []
    
    # Format reports into a clean list of dicts for the template
    for r in raw_reports:
        ts = r.get("timestamp")
        if isinstance(ts, datetime.datetime):
            ts_str = ts.strftime("%Y-%m-%d %H:%M")
        else:
            ts_str = "Recently"
            
        dept = str(r.get("topic_id", "General")).split("_")[0].title()
        
        formatted_report = {
            "id": str(r.get("_id")),
            "status": str(r.get("status", "Open")),
            "display_dept": dept,
            "issue_text": r.get("issue_type", r.get("subtopic", "Incident")),
            "location": r.get("location", "Unknown Location"),
            "impact": r.get("impact_value", r.get("quantity", 0)),
            "timestamp": ts_str,
            "intensity_class": dept.lower(),
            "image_id": r.get("image_id")
        }
        recent_reports.append(formatted_report)

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "total_users": total_users,
            "total_reports": total_reports,
            "open_reports": open_reports,
            "recent_reports": recent_reports
        }
    )

@app.get("/api/stats")
async def get_stats():
    total_users = db.users.count_documents({})
    total_reports = db.reports.count_documents({})
    open_reports = db.reports.count_documents({"status": "Open"})
    
    # Dept counts
    electrical = db.reports.count_documents({"topic_id": "electricity_id", "status": "Open"})
    sewage = db.reports.count_documents({"topic_id": "sewage_id", "status": "Open"})
    plumbing = db.reports.count_documents({"topic_id": "water_id", "status": "Open"})

    return {
        "total_users": total_users,
        "total_reports": total_reports,
        "open_reports": open_reports,
        "depts": {
            "electrical": electrical,
            "sewage": sewage,
            "plumbing": plumbing
        }
    }

@app.get("/api/overview")
async def get_overview():
    total_users = db.users.count_documents({})
    total_reports = db.reports.count_documents({})
    pending = db.reports.count_documents({"status": "Open"})
    resolved = db.reports.count_documents({"status": "Resolved"})
    
    # Dept counts
    electrical = db.reports.count_documents({"topic_id": "electricity_id", "status": "Open"})
    water = db.reports.count_documents({"topic_id": "water_id", "status": "Open"})
    sewage = db.reports.count_documents({"topic_id": "sewage_id", "status": "Open"})

    # Sample historical data
    historical = [
        {"name": "Mon", "value": 4},
        {"name": "Tue", "value": 8},
        {"name": "Wed", "value": 5},
        {"name": "Thu", "value": 12},
        {"name": "Fri", "value": 15}
    ]

    return {
        "stats": {
            "users": total_users,
            "pending": pending,
            "resolved": resolved
        },
        "dept_pending": {
            "electrical": electrical,
            "water": water,
            "sewage": sewage
        },
        "historical_data": historical,
        "efficiency": {
            "electrical": 88
        }
    }

@app.get("/api/reports")
async def get_reports(dept: str = None, status: str = None, search: str = None):
    query = {}
    if dept:
        query["topic_id"] = dept + "_id"
    if status:
        query["status"] = status
    if search:
        query["$or"] = [
            {"issue_type": {"$regex": search, "$options": "i"}},
            {"location": {"$regex": search, "$options": "i"}}
        ]
        
    raw_reports = list(db.reports.find(query).sort("timestamp", -1))
    for r in raw_reports:
        r["_id"] = str(r["_id"])
        if isinstance(r.get("timestamp"), datetime.datetime):
            r["timestamp"] = r["timestamp"].isoformat()
        if isinstance(r.get("resolved_at"), datetime.datetime):
            r["resolved_at"] = r["resolved_at"].isoformat()
    return raw_reports

@app.get("/api/areas")
async def get_areas():
    raw_areas = list(db.areas.find())
    for a in raw_areas:
        a["_id"] = str(a["_id"])
    return raw_areas

@app.get("/api/nudges")
async def get_nudges(dept: str = None):
    query = {}
    if dept:
        query["dept_id"] = dept
    raw_nudges = list(db.nudges.find(query).sort("timestamp", -1))
    for n in raw_nudges:
        n["_id"] = str(n["_id"])
        if isinstance(n.get("timestamp"), datetime.datetime):
            n["timestamp"] = n["timestamp"].isoformat()
    return raw_nudges

@app.post("/api/reports/{report_id}/resolve")
async def resolve_report_endpoint(report_id: str, payload: dict):
    from bson import ObjectId
    db.reports.update_one(
        {"_id": ObjectId(report_id)},
        {"$set": {"status": "Resolved", "resolved_at": datetime.datetime.now(), "resolved_by": payload.get("staff_id")}}
    )
    return {"status": "success"}

@app.post("/api/nudges")
async def create_nudge(payload: dict):
    payload["timestamp"] = datetime.datetime.now()
    db.nudges.insert_one(payload)
    payload["_id"] = str(payload["_id"])
    payload["timestamp"] = payload["timestamp"].isoformat()
    return payload

@app.get("/api/support")
async def get_support():
    reqs = list(db.db["support_requests"].find())
    for r in reqs:
        r["_id"] = str(r["_id"])
    return reqs

@app.get("/api/areas/{area_id}/stats")
async def get_area_stats(area_id: str):
    pending = db.reports.count_documents({"area_id": area_id, "status": "Open"})
    resolved = db.reports.count_documents({"area_id": area_id, "status": "Resolved"})
    return {
        "score": 85,
        "pending": pending,
        "resolved": resolved,
        "impact": 450
    }

@app.get("/api/areas/{area_id}/hotspots")
async def get_area_hotspots(area_id: str):
    return [
        {"location": "Main Junction", "count": 4, "primary_issue": "Pipe Leak"},
        {"location": "Block C", "count": 2, "primary_issue": "Garbage Pile"}
    ]

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8008)
