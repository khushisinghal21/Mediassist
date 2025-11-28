from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.routers.chat import router as chat_router
from app.routers.reminders import router as reminders_router
from app.routers.agents import router as agents_router
from app.routers.notifications import router as notifications_router
from app.routers.prescriptions import router as prescriptions_router
from app.routers.auth import router as auth_router

from app.services.enhanced_reminder_agent import EnhancedReminderAgent
from app.services.inactivity_checkin_service import InactivityCheckInService
from app.services.daily_report_service import DailyReportService
from app.mongodb import mongodb

from pathlib import Path


def create_app() -> FastAPI:
    app = FastAPI(title="MediAssist – Elderly Care Multi-Agent API", version="0.1.0")

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
        allow_headers=["*"],
        expose_headers=["*"],
    )

    # API routes
    app.include_router(auth_router, prefix="/api")
    app.include_router(chat_router, prefix="/api")
    app.include_router(reminders_router, prefix="/api")
    app.include_router(agents_router, prefix="/api")
    app.include_router(notifications_router, prefix="/api")
    app.include_router(prescriptions_router, prefix="/api")

    # Static files
    static_dir = Path("app/static")
    static_app = StaticFiles(directory=str(static_dir), html=True)

    @app.get("/{full_path:path}")
    async def serve_static_get(full_path: str, request: Request):
        """Serve static frontend, skip /api routes."""
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")

        return await static_app.get_response(full_path, request.scope)

    # STARTUP EVENT
    @app.on_event("startup")
    async def startup_event():
        print("\n🚀 Starting MediAssist...")

        # MongoDB initialization
        try:
            mongo_connected = await mongodb.connect_to_mongo()

            if mongo_connected:
                print("✅ MongoDB connection established")
            else:
                print("⚠️  MongoDB connection failed - continuing without MongoDB")
                print("   📝 To fix MongoDB connection:")
                print("   1. Go to MongoDB Atlas → Network Access")
                print("   2. Click 'Add IP Address'")
                print("   3. Add your current IP or 0.0.0.0/0 (testing)")
                print("   4. Wait 1-2 minutes")
                print("   ⚠️  Login/Register features require MongoDB")

        except Exception as e:
            print(f"⚠️  MongoDB initialization error: {e}")
            print("   📝 Check your MONGODB_URL in .env and IP whitelist in MongoDB Atlas")

        # Reminder agent
        global reminder_agent
        reminder_agent = EnhancedReminderAgent()
        app.state.reminder_agent = reminder_agent

        print("⏰ Enhanced Reminder Agent initialized with APScheduler")
        
        # Inactivity check-in service
        global inactivity_checkin_service
        inactivity_checkin_service = InactivityCheckInService(reminder_agent.scheduler)
        inactivity_checkin_service.start()
        
        # Set the global reference in chat router
        import app.routers.chat as chat_module
        chat_module.inactivity_checkin_service = inactivity_checkin_service
        
        print("✅ Inactivity Check-in Service initialized")
        
        # Daily emotion report service
        global daily_report_service
        daily_report_service = DailyReportService(reminder_agent.scheduler)
        daily_report_service.start()
        
        print("✅ Daily Emotion Report Service initialized")

    # SHUTDOWN EVENT
    @app.on_event("shutdown")
    async def shutdown_event():
        print("\n🔄 Shutting down MediAssist...")
        await mongodb.close_mongo_connection()
        print("✅ Shutdown complete\n")

    return app


app = create_app()


@app.get("/health")
async def healthcheck():
    return {"status": "ok"}
