from fastapi import APIRouter, HTTPException
import httpx

router = APIRouter()

@router.get("/companions")
async def get_companions():
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get("https://persona-fetcher-api.up.railway.app/personas")
            if response.status_code != 200:
                raise HTTPException(status_code=response.status_code, detail="Failed to fetch companions")
            return response.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching companions: {str(e)}")