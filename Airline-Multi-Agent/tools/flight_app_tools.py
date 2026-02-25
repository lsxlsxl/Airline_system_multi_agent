from pydantic import BaseModel, Field
from langchain_core.tools import tool
from db import sessionmaker, engine, Flight

SessionLocal = sessionmaker(bind=engine)
class QueryFlightStatusSchema(BaseModel):
    flight_number: str = Field(..., description="航班号，例如 'FLT-200'")

@tool(args_schema=QueryFlightStatusSchema)
def query_flight_status(flight_number: str):
    """查询航班状态。"""
    session = SessionLocal()
    try:
        flight = session.query(Flight).filter_by(flight_number=flight_number).first()
        if not flight:
            return {"messages": [f"未找到航班号 {flight_number}。"]}

        return {
            "flight_number": flight.flight_number,
            "departure": flight.departure,
            "destination": flight.destination,
            "departure_time": flight.departure_time.strftime("%Y-%m-%d %H:%M"),
            "arrival_time": flight.arrival_time.strftime("%Y-%m-%d %H:%M"),
            "gate": flight.gate,
            "status": flight.status.value if hasattr(flight.status, "value") else str(flight.status)
        }
    except Exception as e:
        return {"messages": [f"查询失败，错误原因：{e}"]}
    finally:
        session.close()