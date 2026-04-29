import datetime
import requests
from db.mongo import db
from utils.constants import (
    START_REG, IDLE, SELECT_RESOURCE, SELECT_ISSUE_TYPE, 
    LOCATION_MENU, ENTER_PINCODE, ENTER_LANDMARK, CONFIRM_LOC_SAVE, MANUAL_LOCATION,
    CONFIRM_REPORT, 
    VIEW_SCORE_MENU, VIEW_IMPACT_MENU, VIEW_MORE,
    SELECT_POST_OFFICE, ENTER_HELP_MSG,
    BTN_REPORT, BTN_AREA_SCORE, BTN_MY_IMPACT, BTN_MORE,
    BTN_CANCEL, BTN_BACK, BTN_YES, BTN_HOME, RESOURCES, ISSUE_TYPES,
    BTN_LOC_PIN, BTN_LOC_SAVED, BTN_LOC_MANUAL,
    BTN_VIEW_SCORE, BTN_VIEW_TRENDS, BTN_HOW_SCORE,
    BTN_MY_STATS, BTN_MY_RANK, BTN_MY_HISTORY,
    BTN_LANG, BTN_STATUS, BTN_HELP
)

def show_main_menu():
    return {
        "messages": ["Home Screen 🌍 What would you like to explore?"],
        "options": [BTN_REPORT, BTN_AREA_SCORE, "👤 My History", BTN_MORE]
    }

def process_message(user_id: str, message: str, user_name: str = "User"):
    user = db.get_user(user_id)
    
    if message.strip() == "/start":
        if not user:
            areas = db.get_areas()
            if not areas:
                areas = [{"area_name": "Indiranagar", "area_id": "indiranagar_id"}, {"area_name": "Koramangala", "area_id": "koramangala_id"}]
            options = [area["area_name"] for area in areas]
            return {
                "messages": [f"Welcome {user_name}! 🌿 To start your community green journey, pick an Area:"],
                "options": options
            }
        else:
            db.update_user(user_id, {"state": IDLE})
            return show_main_menu()

    if not user:
        selected_area = message.strip()
        user_data = {
            "user_id": user_id,
            "name": user_name,
            "area_name": selected_area,
            "area_id": selected_area.lower() + "_id",
            "registered_at": datetime.datetime.now(),
            "state": IDLE
        }
        db.add_user(user_data)
        res = show_main_menu()
        res["messages"].insert(0, f"Successfully saved registration for {selected_area}!")
        return res

    state = user.get("state", IDLE)
    temp_data = user.get("temp_data", {})

    if message == BTN_HOME or message == BTN_CANCEL:
        db.update_user(user_id, {"state": IDLE, "temp_data": {}})
        return show_main_menu()

    if state == IDLE:
        if message == BTN_REPORT:
            db.update_user(user_id, {"state": SELECT_RESOURCE})
            return {
                "messages": ["Select Category of your incident:"],
                "options": list(RESOURCES.values()) + [BTN_CANCEL]
            }
        elif message == BTN_AREA_SCORE:
            db.update_user(user_id, {"state": VIEW_SCORE_MENU})
            return {
                "messages": ["Local sustainability scores:"],
                "options": [BTN_VIEW_SCORE, BTN_VIEW_TRENDS, BTN_HOW_SCORE, BTN_BACK]
            }
        elif message == "👤 My History":
            # Query last 5 reports by this user
            reports = list(db.db.reports.find({"user_id": user_id}).sort("timestamp", -1).limit(5))
            res = show_main_menu()
            
            if not reports:
                res["messages"].insert(0, "📈 You haven't submitted any reports yet.")
            else:
                msg = "👤 Your Recent History:\n"
                for idx, r in enumerate(reports, 1):
                    date_str = r['timestamp'].strftime('%Y-%m-%d') if isinstance(r.get('timestamp'), datetime.datetime) else "N/A"
                    msg += f"{idx}. {r.get('issue_type', 'Incident')} at {r.get('location', 'Locality')} ({r.get('status', 'Open')}) on {date_str}\n"
                res["messages"].insert(0, msg.strip())
            return res
        elif message == BTN_MORE:
            db.update_user(user_id, {"state": VIEW_MORE})
            return {
                "messages": ["Settings & Actions:"],
                "options": ["📢 Daily Updates", "📴 Offline Sync", BTN_STATUS, BTN_HELP, BTN_BACK]
            }

    elif state == SELECT_RESOURCE:
        resource_key = next((k for k, v in RESOURCES.items() if v == message), None)
        if not resource_key:
            return {"messages": ["Choose category:"], "options": list(RESOURCES.values()) + [BTN_CANCEL]}
        temp_data["resource"] = resource_key
        db.update_user(user_id, {"state": SELECT_ISSUE_TYPE, "temp_data": temp_data})
        return {
            "messages": ["Select Issue Type:"],
            "options": ISSUE_TYPES.get(resource_key, []) + [BTN_CANCEL]
        }

    elif state == SELECT_ISSUE_TYPE:
        temp_data["issue_type"] = message
        db.update_user(user_id, {"state": LOCATION_MENU, "temp_data": temp_data})
        return {
            "messages": ["Incident location method:"],
            "options": [BTN_LOC_PIN, BTN_LOC_SAVED, BTN_LOC_MANUAL, BTN_CANCEL]
        }

    elif state == LOCATION_MENU:
        if message == BTN_LOC_SAVED:
            temp_data["location"] = user.get("area_name", "Saved Locality")
            db.update_user(user_id, {"state": CONFIRM_LOC_SAVE, "temp_data": temp_data})
            return {"messages": [f"Report location set to '{temp_data['location']}'. Complete report submission?"], "options": [BTN_YES, BTN_CANCEL]}
        elif message == BTN_LOC_PIN:
            db.update_user(user_id, {"state": ENTER_PINCODE})
            return {"messages": ["Type your 6-digit neighborhood Pincode:"], "options": [BTN_CANCEL]}
        elif message == BTN_LOC_MANUAL:
            db.update_user(user_id, {"state": MANUAL_LOCATION})
            return {"messages": ["Enter specific address details:"], "options": [BTN_CANCEL]}

    elif state == ENTER_PINCODE:
        pin = message.strip()
        if not pin.isdigit() or len(pin) != 6:
            return {"messages": ["Please enter a valid 6-digit pincode."], "options": [BTN_CANCEL]}

        try:
            response = requests.get(
                f"https://api.postalpincode.in/pincode/{pin}",
                timeout=10,
                headers={"User-Agent": "EcoTrack-App/1.0"},
            )
            data = response.json()
            if not data or data[0].get("Status") != "Success":
                return {"messages": [f"Invalid pincode: {pin}. Please try again."], "options": [BTN_CANCEL]}

            post_offices = [po.get("Name") for po in (data[0].get("PostOffice") or []) if po.get("Name")]
            if not post_offices:
                return {"messages": [f"No locality found for pincode {pin}. Please try another pincode."], "options": [BTN_CANCEL]}

            temp_data["pincode"] = pin
            temp_data["post_offices"] = post_offices
            db.update_user(user_id, {"state": SELECT_POST_OFFICE, "temp_data": temp_data})
            return {
                "messages": [f"Pincode {pin} validated. Please select your locality:"],
                "options": post_offices + [BTN_CANCEL]
            }
        except requests.exceptions.Timeout:
            return {"messages": ["Verification service timed out. Please try again."], "options": [BTN_CANCEL]}
        except Exception:
            return {"messages": ["Could not validate pincode right now. Please try again."], "options": [BTN_CANCEL]}

    elif state == SELECT_POST_OFFICE:
        post_offices = temp_data.get("post_offices", [])
        if message not in post_offices:
            return {"messages": ["Please select a locality from the list."], "options": post_offices + [BTN_CANCEL]}

        temp_data["locality"] = message
        db.update_user(user_id, {"state": ENTER_LANDMARK, "temp_data": temp_data})
        return {"messages": ["Type landmark details (e.g., Main gate):"], "options": [BTN_CANCEL]}

    elif state == ENTER_LANDMARK:
        temp_data["landmark"] = message
        if temp_data.get("locality"):
            temp_data["location"] = f"{temp_data['locality']}, Near {message}"
        db.update_user(user_id, {"state": CONFIRM_LOC_SAVE, "temp_data": temp_data})
        return {"messages": ["Save these location sequences for future tasks?"], "options": [BTN_YES, "❌ Skip"]}

    elif state == CONFIRM_LOC_SAVE:
        report_payload = {
            "user_id": user_id,
            "area_id": user.get("area_id"),
            "topic_id": temp_data.get("resource", "general") + "_id",
            "issue_type": temp_data.get("issue_type", "Generic"),
            "location": temp_data.get("location") or f"{temp_data.get('pincode', '')} {temp_data.get('landmark', '')}",
            "timestamp": datetime.datetime.now(),
            "status": "Open"
        }
        db.add_report(report_payload)
        db.update_user(user_id, {"state": IDLE, "temp_data": {}})
        res = show_main_menu()
        res["messages"].insert(0, "🚀 Report submitted successfully!")
        return res

    elif state == VIEW_SCORE_MENU:
        db.update_user(user_id, {"state": IDLE})
        res = show_main_menu()
        
        total_complaints = db.db.reports.count_documents({"area_id": user.get("area_id")})
        resolved_complaints = db.db.reports.count_documents({"area_id": user.get("area_id"), "status": "Resolved"})
        
        if total_complaints > 0:
            percentage = (resolved_complaints / total_complaints) * 100
        else:
            percentage = 100.0

        if message == BTN_VIEW_SCORE:
            res["messages"].insert(0, f"📊 Sustainability Performance Score: {percentage:.1f}% ({resolved_complaints}/{total_complaints} resolved).")
        elif message == BTN_VIEW_TRENDS:
            res["messages"].insert(0, "📈 Area efficiency levels trending positive (+4%).")
        elif message == BTN_HOW_SCORE:
            res["messages"].insert(0, "❓ Point tracking calculations are affected by quick maintenance times.")
        return res

    elif state == VIEW_MORE:
        db.update_user(user_id, {"state": IDLE})
        res = show_main_menu()
        if message == BTN_STATUS:
            res["messages"].insert(0, "All services running at peak efficiency.")
        elif message == BTN_HELP:
            res["messages"].insert(0, "Eco-Track automated guidelines.")
        return res

    db.update_user(user_id, {"state": IDLE})
    return show_main_menu()
