from db.mongo import db
from services import admin_service
import datetime

def seed():
    print("Seeding local database 'srihack'...")
    
    # 1. Add Areas
    areas = [
        ("Indiranagar", "560038"),
        ("Koramangala", "560034"),
        ("Whitefield", "560066")
    ]
    for name, pincode in areas:
        if not db.db.areas.find_one({"area_name": name}):
            admin_service.add_area(name, pincode)
            print(f"Added area: {name}")
        else:
            print(f"Area {name} already exists.")
            
    # 2. Add Topics
    topics = [
        ("Water Usage", "Litres"),
        ("Electricity", "kWh"),
        ("Waste Produced", "kg")
    ]
    for name, unit in topics:
        if not db.db.topics.find_one({"name": name}):
            admin_service.add_topic(name, unit)
            print(f"Added topic: {name}")
        else:
            print(f"Topic {name} already exists.")
            
    # 3. Add Sample Users
    sample_users = [
        {
            "user_id": 12345678,
            "name": "Test User 1",
            "area_id": "indiranagar",
            "area_name": "Indiranagar",
            "pincode": "560038",
            "registered_at": datetime.datetime.now()
        }
    ]
    for user_data in sample_users:
        if not db.db.users.find_one({"user_id": user_data["user_id"]}):
            db.add_user(user_data)
            print(f"Added user: {user_data['name']}")
        else:
            print(f"User {user_data['name']} already exists.")
            
    # 4. Add Sample Reports
    sample_reports = [
        {
            "user_id": 9999000,
            "area_id": "indiranagar",
            "area_name": "Indiranagar",
            "topic_id": "sewage_id",
            "issue_type": "Bin Overflowing",
            "location": "Indiranagar 100ft Rd, Near Landmark 1",
            "status": "Resolved",
            "timestamp": datetime.datetime.now() - datetime.timedelta(days=3),
            "impact_value": 0,
            "resolved_at": datetime.datetime.now() - datetime.timedelta(days=2, hours=22),
            "resolved_by": "System Admin"
        },
        {
            "user_id": 9999001,
            "area_id": "koramangala",
            "area_name": "Koramangala",
            "topic_id": "water_id",
            "issue_type": "Pipe Leak",
            "location": "Koramangala 5th Block, 80ft Rd",
            "status": "Open",
            "timestamp": datetime.datetime.now() - datetime.timedelta(days=1),
            "impact_value": 150,
            "resolved_at": None,
            "resolved_by": None
        },
        {
            "user_id": 9999002,
            "area_id": "whitefield",
            "area_name": "Whitefield",
            "topic_id": "electricity_id",
            "issue_type": "Streetlight Out",
            "location": "Whitefield Main Rd, Opposite ITPL",
            "status": "Resolved",
            "timestamp": datetime.datetime.now() - datetime.timedelta(days=5),
            "impact_value": 0,
            "resolved_at": datetime.datetime.now() - datetime.timedelta(days=4),
            "resolved_by": "Field Tech A"
        },
        {
            "user_id": 9999003,
            "area_id": "indiranagar",
            "area_name": "Indiranagar",
            "topic_id": "water_id",
            "issue_type": "Open Hydrant",
            "location": "Indiranagar 12th Main, 3rd Cross",
            "status": "Open",
            "timestamp": datetime.datetime.now() - datetime.timedelta(hours=12),
            "impact_value": 500,
            "resolved_at": None,
            "resolved_by": None
        },
        {
            "user_id": 9999004,
            "area_id": "koramangala",
            "area_name": "Koramangala",
            "topic_id": "sewage_id",
            "issue_type": "Garbage Pile",
            "location": "Koramangala 4th Block",
            "status": "Resolved",
            "timestamp": datetime.datetime.now() - datetime.timedelta(days=2),
            "impact_value": 0,
            "resolved_at": datetime.datetime.now() - datetime.timedelta(days=1, hours=5),
            "resolved_by": "BBMP Worker"
        },
        {
            "user_id": 9999005,
            "area_id": "whitefield",
            "area_name": "Whitefield",
            "topic_id": "water_id",
            "issue_type": "No Supply",
            "location": "ECC Road, Whitefield",
            "status": "Open",
            "timestamp": datetime.datetime.now() - datetime.timedelta(hours=2),
            "impact_value": 0,
            "resolved_at": None,
            "resolved_by": None
        },
        {
            "user_id": 9999006,
            "area_id": "indiranagar",
            "area_name": "Indiranagar",
            "topic_id": "electricity_id",
            "issue_type": "Power Theft",
            "location": "CMH Road, Indiranagar",
            "status": "Resolved",
            "timestamp": datetime.datetime.now() - datetime.timedelta(days=7),
            "impact_value": 0,
            "resolved_at": datetime.datetime.now() - datetime.timedelta(days=6),
            "resolved_by": "BESCOM"
        },
        {
            "user_id": 9999007,
            "area_id": "koramangala",
            "area_name": "Koramangala",
            "topic_id": "electricity_id",
            "issue_type": "Fallen Wire",
            "location": "Koramangala 1st Block",
            "status": "Open",
            "timestamp": datetime.datetime.now() - datetime.timedelta(hours=6),
            "impact_value": 200,
            "resolved_at": None,
            "resolved_by": None
        },
        {
            "user_id": 9999008,
            "area_id": "whitefield",
            "area_name": "Whitefield",
            "topic_id": "sewage_id",
            "issue_type": "Clogged Drain",
            "location": "Hope Farm Circle",
            "status": "Resolved",
            "timestamp": datetime.datetime.now() - datetime.timedelta(days=4),
            "impact_value": 0,
            "resolved_at": datetime.datetime.now() - datetime.timedelta(days=3, hours=10),
            "resolved_by": "System Admin"
        },
        {
            "user_id": 9999009,
            "area_id": "indiranagar",
            "area_name": "Indiranagar",
            "topic_id": "water_id",
            "issue_type": "Water Wastage",
            "location": "Indiranagar 100ft Rd",
            "status": "Open",
            "timestamp": datetime.datetime.now() - datetime.timedelta(hours=1),
            "impact_value": 50,
            "resolved_at": None,
            "resolved_by": None
        },
        {
            "user_id": 9999010,
            "area_id": "koramangala",
            "area_name": "Koramangala",
            "topic_id": "sewage_id",
            "issue_type": "Open Manhole",
            "location": "Sony World Signal",
            "status": "Open",
            "timestamp": datetime.datetime.now() - datetime.timedelta(hours=18),
            "impact_value": 100,
            "resolved_at": None,
            "resolved_by": None
        },
        {
            "user_id": 9999011,
            "area_id": "whitefield",
            "area_name": "Whitefield",
            "topic_id": "electricity_id",
            "issue_type": "Transformer Sparking",
            "location": "Varthur Road",
            "status": "Resolved",
            "timestamp": datetime.datetime.now() - datetime.timedelta(days=8),
            "impact_value": 0,
            "resolved_at": datetime.datetime.now() - datetime.timedelta(days=8, hours=2),
            "resolved_by": "BESCOM Emergency"
        },
        {
            "user_id": 9999012,
            "area_id": "indiranagar",
            "area_name": "Indiranagar",
            "topic_id": "sewage_id",
            "issue_type": "Sewage Leak",
            "location": "HAL 2nd Stage",
            "status": "Open",
            "timestamp": datetime.datetime.now() - datetime.timedelta(days=1, hours=4),
            "impact_value": 300,
            "resolved_at": None,
            "resolved_by": None
        },
        {
            "user_id": 9999013,
            "area_id": "koramangala",
            "area_name": "Koramangala",
            "topic_id": "water_id",
            "issue_type": "Contaminated Water",
            "location": "Ejipura",
            "status": "Open",
            "timestamp": datetime.datetime.now() - datetime.timedelta(hours=5),
            "impact_value": 0,
            "resolved_at": None,
            "resolved_by": None
        },
        {
            "user_id": 9999014,
            "area_id": "whitefield",
            "area_name": "Whitefield",
            "topic_id": "sewage_id",
            "issue_type": "Dumping on Road",
            "location": "Marathahalli Bridge",
            "status": "Resolved",
            "timestamp": datetime.datetime.now() - datetime.timedelta(days=3),
            "impact_value": 0,
            "resolved_at": datetime.datetime.now() - datetime.timedelta(days=2, hours=20),
            "resolved_by": "BBMP Cleanup"
        }
    ]

    for report in sample_reports:
        # Check if report already seeded using unique user_id and timestamp
        if not db.db.reports.find_one({"user_id": report["user_id"], "timestamp": report["timestamp"]}):
            db.db.reports.insert_one(report)
            print(f"Added sample report for user {report['user_id']}")
            
    print("Seeding complete.")

if __name__ == "__main__":
    seed()
