from pymongo import MongoClient, ASCENDING, DESCENDING
import config
from utils.errors import DatabaseError
import logging

logger = logging.getLogger(__name__)

class Database:
    def __init__(self):
        try:
            self.client = MongoClient(
                config.MONGO_URI, 
                serverSelectionTimeoutMS=15000,
                connectTimeoutMS=10000,
                socketTimeoutMS=10000,
                retryWrites=True,
                retryReads=True,
                tlsAllowInvalidCertificates=True
            )
            self.db = self.client[config.DB_NAME]
            # Collections
            self.users = self.db["users"]
            self.areas = self.db["areas"]
            self.topics = self.db["topics"]
            self.reports = self.db["reports"]
            self.nudges = self.db["nudges"]
            self.staff = self.db["staff"]
            self.scores = self.db["scores"]
            
            # Lazy connection — don't crash on startup if Atlas is mid-election
            try:
                self.client.server_info()
                self._ensure_indexes()
                print("[OK] MongoDB connected successfully")
            except Exception:
                print("[WARN] MongoDB lazy mode - will connect on first query")
        except Exception as e:
            print(f"DATABASE CONNECTION ERROR: {e}")
            logger.error(f"Failed to connect to MongoDB: {e}")
            raise DatabaseError(f"Database connection failed: {e}")

    def _ensure_indexes(self):
        self.users.create_index([("user_id", ASCENDING)], unique=True)
        self.reports.create_index([("timestamp", DESCENDING)])
        self.reports.create_index([("status", ASCENDING), ("timestamp", DESCENDING)])
        self.reports.create_index([("topic_id", ASCENDING), ("status", ASCENDING), ("timestamp", DESCENDING)])
        self.reports.create_index([("area_id", ASCENDING), ("status", ASCENDING), ("timestamp", DESCENDING)])
        self.reports.create_index([("report_id", ASCENDING)], unique=True, sparse=True)
        self.nudges.create_index([("dept_id", ASCENDING), ("timestamp", DESCENDING)])
        self.db["support_requests"].create_index([("status", ASCENDING), ("timestamp", DESCENDING)])

    def safe_execute(func):
        """Decorator to wrap database operations with error handling"""
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                logger.error(f"Database operation failed in {func.__name__}: {e}")
                raise DatabaseError(f"Operation failed: {e}")
        return wrapper

    @safe_execute
    def get_user(self, user_id):
        return self.users.find_one({"user_id": user_id})

    @safe_execute
    def add_user(self, user_data):
        return self.users.insert_one(user_data)

    @safe_execute
    def update_user(self, user_id, update_data):
        return self.users.update_one({"user_id": user_id}, {"$set": update_data})

    @safe_execute
    def get_active_topics(self):
        return list(self.topics.find({"is_active": True}))

    @safe_execute
    def get_areas(self):
        return list(self.areas.find({"is_active": True}))

    @safe_execute
    def add_report(self, report_data):
        if "report_id" not in report_data:
            import random
            import string
            import datetime
            # Generate human-readable unique ID: ET-[MONTH][RANDOM]
            # e.g., ET-04A1Z
            month = datetime.datetime.now().strftime("%m")
            suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
            report_data["report_id"] = f"ET-{month}{suffix}"
        return self.reports.insert_one(report_data)

    @safe_execute
    def add_or_increment_report(self, report_data):
        import datetime
        import random
        import string

        now = datetime.datetime.now()
        query = {
            "pincode": report_data.get("pincode"),
            "locality": report_data.get("locality"),
            "topic_id": report_data.get("topic_id"),
            "issue_type": report_data.get("issue_type"),
            "status": "Open"
        }

        report_data.setdefault("frequency", 1)
        report_data.setdefault("last_updated", now)
        if "report_id" not in report_data:
            month = now.strftime("%m")
            suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
            report_data["report_id"] = f"ET-{month}{suffix}"

        return self.reports.update_one(
            query,
            {
                "$inc": {"frequency": 1},
                "$set": {"last_updated": now},
                "$setOnInsert": report_data
            },
            upsert=True
        )

    @safe_execute
    def get_open_reports(self, area_id):
        return list(self.reports.find({"area_id": area_id, "status": "Open"}))

    @safe_execute
    def add_staff(self, staff_data):
        return self.staff.update_one(
            {"user_id": staff_data["user_id"]},
            {"$set": staff_data},
            upsert=True
        )

    @safe_execute
    def is_staff(self, user_id):
        return self.staff.find_one({"user_id": user_id})

    @safe_execute
    def get_dept_reports(self, dept_id, status="Open"):
        return list(self.reports.find({"topic_id": dept_id, "status": status}))

    @safe_execute
    def resolve_report(self, report_id, staff_id):
        from bson import ObjectId
        import datetime
        return self.reports.update_one(
            {"_id": ObjectId(report_id)},
            {"$set": {
                "status": "Resolved",
                "resolved_at": datetime.datetime.now(),
                "resolved_by": staff_id
            }}
        )

    @safe_execute
    def get_area_score(self, area_id):
        area = self.areas.find_one({"area_id": area_id})
        return area.get("current_score", 100) if area else 100

    @safe_execute
    def update_area_score(self, area_id, score_delta):
        return self.areas.update_one(
            {"area_id": area_id},
            {"$inc": {"current_score": score_delta}, "$setOnInsert": {"current_score": 100}},
            upsert=True
        )

    @safe_execute
    def add_nudge(self, nudge_data):
        return self.nudges.insert_one(nudge_data)

    @safe_execute
    def get_nudges(self, dept_id):
        return list(self.nudges.find({"dept_id": dept_id.lower()}).sort("timestamp", -1))

    @safe_execute
    def add_support_request(self, request_data):
        return self.db["support_requests"].insert_one(request_data)

    @safe_execute
    def get_support_requests(self):
        return list(self.db["support_requests"].find().sort("timestamp", -1))

# Global database instance
db = Database()
