from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import sys
from pathlib import Path
import datetime
import time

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

# ─── In-memory cache to avoid hammering MongoDB Atlas on every poll ───
_cache = {}
CACHE_TTL = 10  # seconds

def _get_cached(key):
    entry = _cache.get(key)
    if entry and (time.time() - entry["ts"]) < CACHE_TTL:
        return entry["data"]
    return None

def _set_cached(key, data):
    _cache[key] = {"data": data, "ts": time.time()}

# ─── Ensure indexes exist on startup (runs once) ───
@app.on_event("startup")
async def create_indexes():
    db.reports.create_index([("status", 1)])
    db.reports.create_index([("topic_id", 1), ("status", 1)])
    db.reports.create_index([("area_id", 1), ("status", 1)])
    db.reports.create_index([("timestamp", -1)])
    db.reports.create_index([("user_id", 1), ("timestamp", -1)])
    db.users.create_index([("user_id", 1)], unique=True)
    print("[OK] MongoDB indexes ensured")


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
    cached = _get_cached("stats")
    if cached:
        return cached

    total_users = db.users.count_documents({})
    total_reports = db.reports.count_documents({})
    open_reports = db.reports.count_documents({"status": "Open"})
    
    electrical = db.reports.count_documents({"topic_id": "electricity_id", "status": "Open"})
    sewage = db.reports.count_documents({"topic_id": "sewage_id", "status": "Open"})
    plumbing = db.reports.count_documents({"topic_id": "water_id", "status": "Open"})

    result = {
        "total_users": total_users,
        "total_reports": total_reports,
        "open_reports": open_reports,
        "depts": {
            "electrical": electrical,
            "sewage": sewage,
            "plumbing": plumbing
        }
    }
    _set_cached("stats", result)
    return result

@app.get("/api/overview")
async def get_overview():
    cached = _get_cached("overview")
    if cached:
        return cached

    now = datetime.datetime.now()
    start_7d = (now - datetime.timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0)

    # Single aggregation pipeline for totals, department stats, and historical trend
    pipeline = [
        {"$facet": {
            "total": [{"$count": "n"}],
            "open": [{"$match": {"status": "Open"}}, {"$count": "n"}],
            "resolved": [{"$match": {"status": "Resolved"}}, {"$count": "n"}],
            "elec": [{"$match": {"topic_id": "electricity_id", "status": "Open"}}, {"$count": "n"}],
            "water": [{"$match": {"topic_id": "water_id", "status": "Open"}}, {"$count": "n"}],
            "sewage": [{"$match": {"topic_id": "sewage_id", "status": "Open"}}, {"$count": "n"}],
            "by_topic": [
                {"$group": {
                    "_id": "$topic_id",
                    "total": {"$sum": 1},
                    "resolved": {"$sum": {"$cond": [{"$eq": ["$status", "Resolved"]}, 1, 0]}}
                }}
            ],
            "historical": [
                {"$match": {"timestamp": {"$gte": start_7d}}},
                {"$group": {
                    "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$timestamp"}},
                    "count": {"$sum": 1}
                }}
            ]
        }}
    ]
    agg = list(db.reports.aggregate(pipeline))
    f = agg[0] if agg else {}
    
    def _val(key):
        arr = f.get(key, [])
        return arr[0]["n"] if arr else 0

    total_users = db.users.estimated_document_count()
    topic_map = {row.get("_id"): row for row in f.get("by_topic", []) if row.get("_id")}
    historical_map = {row.get("_id"): row.get("count", 0) for row in f.get("historical", [])}
    historical = []
    for i in range(7):
        day = now - datetime.timedelta(days=6 - i)
        key = day.strftime("%Y-%m-%d")
        historical.append({"name": day.strftime("%a"), "value": historical_map.get(key, 0)})

    def _eff(topic_id: str) -> float:
        row = topic_map.get(topic_id, {})
        total = row.get("total", 0)
        resolved = row.get("resolved", 0)
        return round((resolved / total * 100), 1) if total else 0.0

    result = {
        "stats": {
            "users": total_users,
            "pending": _val("open"),
            "resolved": _val("resolved")
        },
        "dept_pending": {
            "electrical": _val("elec"),
            "water": _val("water"),
            "sewage": _val("sewage")
        },
        "historical_data": historical,
        "efficiency": {
            "electrical": _eff("electricity_id"),
            "water": _eff("water_id"),
            "sewage": _eff("sewage_id")
        }
    }
    _set_cached("overview", result)
    return result

@app.get("/api/reports")
async def get_reports(dept: str = None, status: str = None, search: str = None, page: int = 1):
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
        
    limit = 10
    skip = (page - 1) * limit
    
    # Use projection to only return fields we need
    projection = {
        "_id": 1, "user_id": 1, "area_id": 1, "area_name": 1,
        "topic_id": 1, "issue_type": 1, "location": 1,
        "status": 1, "timestamp": 1, "resolved_at": 1, "resolved_by": 1,
        "impact_value": 1
    }
    
    raw_reports = list(db.reports.find(query, projection).sort("timestamp", -1).skip(skip).limit(limit))
    for r in raw_reports:
        r["_id"] = str(r["_id"])
        if isinstance(r.get("timestamp"), datetime.datetime):
            r["timestamp"] = r["timestamp"].isoformat()
        if isinstance(r.get("resolved_at"), datetime.datetime):
            r["resolved_at"] = r["resolved_at"].isoformat()
    return raw_reports

@app.get("/api/areas")
async def get_areas():
    cached = _get_cached("areas")
    if cached:
        return cached
    raw_areas = list(db.areas.find())
    for a in raw_areas:
        a["_id"] = str(a["_id"])
    _set_cached("areas", raw_areas)
    return raw_areas

@app.get("/api/nudges")
async def get_nudges(dept: str = None):
    query = {}
    if dept:
        query["dept_id"] = dept
    raw_nudges = list(db.nudges.find(query).sort("timestamp", -1).limit(20))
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
    # Invalidate overview cache on mutation
    _cache.pop("overview", None)
    _cache.pop("stats", None)
    return {"status": "success"}

@app.post("/api/nudges")
async def create_nudge(payload: dict):
    payload["timestamp"] = datetime.datetime.now()
    inserted = db.nudges.insert_one(payload)
    payload["_id"] = str(inserted.inserted_id)
    payload["timestamp"] = payload["timestamp"].isoformat()
    return payload

@app.get("/api/support")
async def get_support():
    cached = _get_cached("support")
    if cached:
        return cached
    reqs = list(db.db["support_requests"].find({}, {"message": 1, "name": 1, "status": 1, "timestamp": 1, "user_id": 1, "area_name": 1}).sort("timestamp", -1).limit(50))
    for r in reqs:
        r["_id"] = str(r["_id"])
    _set_cached("support", reqs)
    return reqs

@app.post("/api/support/{req_id}/resolve")
async def resolve_support(req_id: str):
    from bson import ObjectId
    db.db["support_requests"].update_one(
        {"_id": ObjectId(req_id)},
        {"$set": {"status": "Resolved"}}
    )
    _cache.pop("support", None)
    return {"status": "success"}

@app.get("/api/areas/{area_id}/stats")
async def get_area_stats(area_id: str):
    cache_key = f"area_stats_{area_id}"
    cached = _get_cached(cache_key)
    if cached:
        return cached
    
    area = db.areas.find_one({"area_id": area_id})

    # Single aggregation for pending/resolved/impact
    pipeline = [
        {"$match": {"area_id": area_id}},
        {"$facet": {
            "open": [{"$match": {"status": "Open"}}, {"$count": "n"}],
            "resolved": [{"$match": {"status": "Resolved"}}, {"$count": "n"}],
            "impact": [{"$group": {"_id": None, "sum": {"$sum": {"$ifNull": ["$impact_value", 0]}}}}]
        }}
    ]
    agg = list(db.reports.aggregate(pipeline))
    f = agg[0] if agg else {}
    pending = f.get("open", [{}])[0].get("n", 0) if f.get("open") else 0
    resolved = f.get("resolved", [{}])[0].get("n", 0) if f.get("resolved") else 0
    impact = f.get("impact", [{}])[0].get("sum", 0) if f.get("impact") else 0
    total = pending + resolved
    derived_score = round((resolved / total) * 100) if total else 100
    score = area.get("current_score", derived_score) if area else derived_score
    
    result = {
        "score": score,
        "pending": pending,
        "resolved": resolved,
        "impact": impact
    }
    _set_cached(cache_key, result)
    return result

@app.get("/api/areas/{area_id}/hotspots")
async def get_area_hotspots(area_id: str):
    cache_key = f"area_hotspots_{area_id}"
    cached = _get_cached(cache_key)
    if cached:
        return cached

    pipeline = [
        {"$match": {"area_id": area_id}},
        {"$group": {
            "_id": {"$ifNull": ["$location", "Unknown Location"]},
            "count": {"$sum": 1},
            "issue_types": {"$push": "$issue_type"}
        }},
        {"$sort": {"count": -1}},
        {"$limit": 5}
    ]
    rows = list(db.reports.aggregate(pipeline))
    hotspots = []
    for row in rows:
        issues = [i for i in row.get("issue_types", []) if i]
        primary_issue = max(set(issues), key=issues.count) if issues else "General"
        hotspots.append({
            "location": row.get("_id", "Unknown Location"),
            "count": row.get("count", 0),
            "primary_issue": primary_issue
        })

    _set_cached(cache_key, hotspots)
    return hotspots

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8010)
