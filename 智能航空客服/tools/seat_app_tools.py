from pydantic import BaseModel, Field
from langchain_core.tools import tool
from db import sessionmaker, engine, Passenger, Flight, Seat, Booking

SessionLocal = sessionmaker(bind=engine)

class SeatLookupSchema(BaseModel):
    confirmation_number: str = Field(..., description="预订的确认号")

class UpdateSeatSchema(BaseModel):
    confirmation_number: str = Field(..., description="预订的确认号")
    new_seat_number: str = Field(..., description="新的座位号")

def get_available_seats_by_seating(confirmation_number: str):
    """根据确认号查找该航班的所有座位，显示占用状态并高亮当前座位。"""
    session = SessionLocal()
    try:
        # 查找当前预订
        booking = session.query(Booking).filter_by(confirmation_number=confirmation_number).first()
        if not booking:
            return {"messages": [f"未找到确认号 {confirmation_number} 的预订。"]}

        flight_id = booking.flight_id
        seats = session.query(Seat).filter_by(flight_id=flight_id).all()
        if not seats:
            return {"messages": [f"未找到该航班的座位信息。"]}

        current_seat_number = booking.seat.seat_number if booking.seat else None

        seat_map = {}
        for s in seats:
            row = ''.join(filter(str.isdigit, s.seat_number)) or "?"
            # 当前用户的座位特殊标识
            if s.seat_number == current_seat_number:
                symbol = "⭐"  # 当前乘客座位
            else:
                symbol = "✅" if s.booking is None else "❌"
            seat_map.setdefault(row, []).append(f"{s.seat_number}[{symbol}]")

        formatted_rows = []
        for row in sorted(seat_map.keys(), key=lambda x: int(x) if x.isdigit() else 0):
            formatted_rows.append(" ".join(sorted(seat_map[row])))

        formatted_display = "\n".join(formatted_rows)
        message = (
            f"以下是航班 {booking.flight.flight_number} 的座位图：\n\n"
            f"{formatted_display}\n\n"
            f"说明：[✅]=空座，[❌]=已占，[⭐]=您当前的座位"
        )
        return {"messages": [message.strip()]}
    finally:
        session.close()


@tool(args_schema=UpdateSeatSchema)
def update_seat(confirmation_number: str, new_seat_number: str):
    """修改预订的座位（原座位释放，新座位占用）。"""
    session = SessionLocal()
    try:
        booking = session.query(Booking).filter_by(confirmation_number=confirmation_number).first()
        if not booking:
            return {"messages": [f"未找到确认号 {confirmation_number} 的预订。"]}

        # 当前航班
        flight_id = booking.flight_id

        # 查找新座位
        new_seat = session.query(Seat).filter_by(flight_id=flight_id, seat_number=new_seat_number).first()
        if not new_seat:
            return {"messages": [f"座位 {new_seat_number} 不存在。"]}
        if new_seat.booking:
            return {"messages": [f"座位 {new_seat_number} 已被占用。"]}

        # 释放旧座位（解除关联）
        old_seat = booking.seat
        if old_seat:
            old_seat.booking = None

        # 占用新座位
        booking.seat = new_seat
        session.commit()

        return {"messages": [
            f"确认号 {confirmation_number} 的座位已从 {old_seat.seat_number if old_seat else '无'} "
            f"更新为 {new_seat_number}。"
        ]}
    except Exception as e:
        session.rollback()
        return {"messages": [f"更新失败，错误原因：{e}"]}
    finally:
        session.close()
