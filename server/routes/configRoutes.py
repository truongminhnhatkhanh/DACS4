from fastapi import APIRouter, Depends
from server.middleware.auth import authenticate
from server.config.iceServers import get_ice_servers

router = APIRouter(prefix="/config", tags=["config"])

@router.get("/ice-servers")
async def iceServers(user: dict = Depends(authenticate)):
    return {"iceServers": get_ice_servers()}
