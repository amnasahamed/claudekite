"""
FastAPI REST API Server with WebSocket support.
Provides endpoints for managing the trading system.
"""

import asyncio
from typing import Any, Dict, List, Optional
from datetime import datetime

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from claudekite import __version__
from claudekite.core.config import settings
from claudekite.core.logger import get_logger
from claudekite.services.agent_orchestrator import AgentOrchestrator

# Initialize logger
logger = get_logger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="ClaudeKite Trading System API",
    description="Production-ready automated trading system for Zerodha",
    version=__version__,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global orchestrator instance
orchestrator: Optional[AgentOrchestrator] = None

# WebSocket connections
active_websockets: List[WebSocket] = []


# Pydantic models for API
class OrderModel(BaseModel):
    """Order specification model."""
    tradingsymbol: str
    exchange: str = "NSE"
    transaction_type: str  # BUY, SELL
    quantity: int = Field(gt=0)
    order_type: str = "MARKET"
    product: str = "MIS"
    price: Optional[float] = None
    trigger_price: Optional[float] = None


class BasketModel(BaseModel):
    """Basket configuration model."""
    basket_id: str
    basket_name: str
    description: Optional[str] = None
    orders: List[OrderModel]
    schedule_type: str = "daily"
    execution_time: str = "09:15:00"
    enabled: bool = True
    dry_run: bool = False
    pre_alert: bool = True
    pre_alert_minutes: int = 5


class ExecuteBasketRequest(BaseModel):
    """Execute basket request model."""
    basket_name: str
    orders: List[OrderModel]
    dry_run: bool = False


@app.on_event("startup")
async def startup_event():
    """Initialize orchestrator on startup."""
    global orchestrator
    logger.info("Starting ClaudeKite API server...")

    try:
        orchestrator = AgentOrchestrator()
        await orchestrator.start()
        logger.info("Orchestrator started successfully")
    except Exception as e:
        logger.error(f"Failed to start orchestrator: {e}")
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    global orchestrator
    logger.info("Shutting down ClaudeKite API server...")

    if orchestrator:
        await orchestrator.stop()
        logger.info("Orchestrator stopped")


# Health and status endpoints
@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "ClaudeKite Trading System",
        "version": __version__,
        "status": "running",
        "timestamp": datetime.now().isoformat(),
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")

    health = await orchestrator.health_check()

    if not health["healthy"]:
        raise HTTPException(status_code=503, detail="System unhealthy")

    return health


@app.get("/status")
async def get_status():
    """Get comprehensive system status."""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")

    status = await orchestrator.get_system_status()
    return status


# Basket management endpoints
@app.post("/baskets")
async def create_basket(basket: BasketModel):
    """Create and schedule a new basket."""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")

    try:
        basket_config = basket.dict()
        result = orchestrator.schedule_basket(basket_config)
        await broadcast_message({"type": "basket_created", "data": result})
        return {"success": True, "basket": result}
    except Exception as e:
        logger.error(f"Failed to create basket: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/baskets")
async def list_baskets():
    """List all scheduled baskets."""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")

    baskets = orchestrator.scheduler.get_scheduled_baskets()

    return {
        "baskets": [
            {
                "basket_id": b.basket_id,
                "basket_name": b.basket_name,
                "schedule_type": b.schedule_type.value,
                "execution_time": b.execution_time.isoformat(),
                "enabled": b.enabled,
                "run_count": b.run_count,
                "last_run": b.last_run.isoformat() if b.last_run else None,
                "next_run": orchestrator.scheduler.get_next_execution_time(b.basket_id).isoformat()
                    if orchestrator.scheduler.get_next_execution_time(b.basket_id) else None,
            }
            for b in baskets
        ]
    }


@app.get("/baskets/{basket_id}")
async def get_basket(basket_id: str):
    """Get basket details."""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")

    basket = orchestrator.scheduler.get_basket(basket_id)

    if not basket:
        raise HTTPException(status_code=404, detail="Basket not found")

    return {
        "basket_id": basket.basket_id,
        "basket_name": basket.basket_name,
        "schedule_type": basket.schedule_type.value,
        "execution_time": basket.execution_time.isoformat(),
        "orders": basket.orders,
        "enabled": basket.enabled,
        "dry_run": basket.dry_run,
        "run_count": basket.run_count,
        "last_run": basket.last_run.isoformat() if basket.last_run else None,
    }


@app.delete("/baskets/{basket_id}")
async def delete_basket(basket_id: str):
    """Delete a scheduled basket."""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")

    success = orchestrator.scheduler.unschedule_basket(basket_id)

    if not success:
        raise HTTPException(status_code=404, detail="Basket not found")

    await broadcast_message({"type": "basket_deleted", "basket_id": basket_id})
    return {"success": True, "message": "Basket deleted"}


@app.post("/baskets/{basket_id}/enable")
async def enable_basket(basket_id: str):
    """Enable a basket."""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")

    success = orchestrator.scheduler.enable_basket(basket_id)

    if not success:
        raise HTTPException(status_code=404, detail="Basket not found")

    await broadcast_message({"type": "basket_enabled", "basket_id": basket_id})
    return {"success": True, "message": "Basket enabled"}


@app.post("/baskets/{basket_id}/disable")
async def disable_basket(basket_id: str):
    """Disable a basket."""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")

    success = orchestrator.scheduler.disable_basket(basket_id)

    if not success:
        raise HTTPException(status_code=404, detail="Basket not found")

    await broadcast_message({"type": "basket_disabled", "basket_id": basket_id})
    return {"success": True, "message": "Basket disabled"}


# Execution endpoints
@app.post("/execute")
async def execute_basket(request: ExecuteBasketRequest, background_tasks: BackgroundTasks):
    """Execute a basket immediately."""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")

    # Convert Pydantic models to dicts
    orders = [order.dict() for order in request.orders]

    # Execute in background
    background_tasks.add_task(
        execute_and_broadcast,
        request.basket_name,
        orders,
        request.dry_run
    )

    return {
        "success": True,
        "message": f"Basket '{request.basket_name}' execution started",
        "orders_count": len(orders),
    }


async def execute_and_broadcast(basket_name: str, orders: List[Dict], dry_run: bool):
    """Execute basket and broadcast results."""
    try:
        result = await orchestrator.execute_basket(basket_name, orders, dry_run)
        await broadcast_message({"type": "execution_complete", "data": result})
    except Exception as e:
        logger.error(f"Execution failed: {e}")
        await broadcast_message({
            "type": "execution_failed",
            "basket_name": basket_name,
            "error": str(e)
        })


# Agent management endpoints
@app.get("/agents")
async def get_agents():
    """Get status of all agents."""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")

    status = await orchestrator.get_system_status()
    return status["agents"]


@app.post("/agents/{agent_name}/restart")
async def restart_agent(agent_name: str):
    """Restart a specific agent."""
    if not orchestrator:
        raise HTTPException(status_code=503, detail="Orchestrator not initialized")

    success = await orchestrator.restart_agent(agent_name)

    if not success:
        raise HTTPException(status_code=400, detail=f"Failed to restart agent: {agent_name}")

    await broadcast_message({"type": "agent_restarted", "agent_name": agent_name})
    return {"success": True, "message": f"Agent {agent_name} restarted"}


# WebSocket endpoint for real-time updates
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates."""
    await websocket.accept()
    active_websockets.append(websocket)

    try:
        while True:
            # Keep connection alive and listen for client messages
            data = await websocket.receive_text()
            logger.debug(f"Received WS message: {data}")

    except WebSocketDisconnect:
        active_websockets.remove(websocket)
        logger.info("WebSocket client disconnected")


async def broadcast_message(message: Dict[str, Any]):
    """Broadcast message to all connected WebSocket clients."""
    if not active_websockets:
        return

    message["timestamp"] = datetime.now().isoformat()

    disconnected = []
    for websocket in active_websockets:
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.error(f"Failed to send WS message: {e}")
            disconnected.append(websocket)

    # Remove disconnected clients
    for ws in disconnected:
        active_websockets.remove(ws)


def main():
    """Run the API server."""
    import uvicorn

    uvicorn.run(
        "claudekite.api.server:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.app_debug,
        workers=1 if settings.app_debug else settings.api_workers,
    )


if __name__ == "__main__":
    main()
