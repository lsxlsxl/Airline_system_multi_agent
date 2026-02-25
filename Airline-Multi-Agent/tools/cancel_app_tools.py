from pydantic import BaseModel, Field
from langchain_core.tools import tool
from db import sessionmaker, engine, Passenger, Flight, Seat, Booking

SessionLocal = sessionmaker(bind=engine)

class CancelBookingSchema(BaseModel):
    confirmation_number: str = Field(..., description="预订的确认号")

@tool(args_schema=CancelBookingSchema)
def cancel_booking(confirmation_number: str):
    """取消一个航班预订。"""
    session = SessionLocal()
    try:
        booking = session.query(Booking).filter_by(confirmation_number=confirmation_number).first()
        if not booking:
            return {"messages": [f"未找到确认号 {confirmation_number} 的预订。"]}

        session.delete(booking)
        session.commit()
        return {"messages": [f"预订 {confirmation_number} 已成功取消。"]}
    except Exception as e:
        session.rollback()
        return {"messages": [f"取消失败，错误原因：{e}"]}
    finally:
        session.close()