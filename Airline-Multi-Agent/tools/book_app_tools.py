from pydantic import BaseModel, Field
from langchain_core.tools import tool
import random, string, datetime
from db import sessionmaker, engine, Passenger, Flight, Seat, Booking

SessionLocal = sessionmaker(bind=engine)

class SearchFlightSchema(BaseModel):
    departure: str = Field(..., description="出发城市")
    destination: str = Field(..., description="到达城市")
    date: str = Field(..., description="出发日期，格式YYYY-MM-DD")

@tool(args_schema=SearchFlightSchema)
def search_flights(departure: str, destination: str, date: str):
    """根据出发地、目的地和日期搜索航班。"""
    session = SessionLocal()
    try:
        date_start = datetime.datetime.strptime(date, "%Y-%m-%d")
        date_end = date_start + datetime.timedelta(days=1)

        flights = (
            session.query(Flight)
            .filter(
                Flight.departure.like(f"%{departure}%"),
                Flight.destination.like(f"%{destination}%"),
                Flight.departure_time >= date_start,
                Flight.departure_time < date_end,
            )
            .all()
        )

        if not flights:
            return {"messages": [f"未找到从 {departure} 到 {destination} 在 {date} 出发的航班。"]}

        formatted = [
            f"航班号：{f.flight_number}\n"
            f"出发：{f.departure_time.strftime('%Y-%m-%d %H:%M')} - {f.departure}\n"
            f"到达：{f.arrival_time.strftime('%Y-%m-%d %H:%M')} - {f.destination}\n"
            f"登机口：{f.gate}，状态：{f.status.value if hasattr(f.status,'value') else f.status}\n"
            for f in flights
        ]
        return {"messages": ["以下是可选航班：\n" + "\n---\n".join(formatted)]}
    finally:
        session.close()


class SeatQuerySchema(BaseModel):
    flight_number: str = Field(..., description="航班号")

@tool(args_schema=SeatQuerySchema)
def get_available_seats(flight_number: str):
    """展示某航班的空座位。"""
    session = SessionLocal()
    try:
        # 查找航班
        flight = session.query(Flight).filter_by(flight_number=flight_number).first()
        if not flight:
            return {"messages": [f"未找到航班号 {flight_number}。"]}

        # 获取该航班的所有座位
        seats = session.query(Seat).filter_by(flight_id=flight.flight_id).all()
        if not seats:
            return {"messages": [f"未找到航班 {flight_number} 的座位信息。"]}

        # 构建座位分排映射
        seat_map = {}
        for s in seats:
            row = ''.join(filter(str.isdigit, s.seat_number)) or "?"
            symbol = "✅" if s.booking is None else "❌"
            seat_map.setdefault(row, []).append(f"{s.seat_number}[{symbol}]")

        # 按行排序与输出
        formatted_rows = []
        for row in sorted(seat_map.keys(), key=lambda x: int(x) if x.isdigit() else 0):
            formatted_rows.append(" ".join(sorted(seat_map[row])))

        formatted_display = "\n".join(formatted_rows)

        # 拼接最终信息
        message = (
            f"以下是航班 {flight.flight_number} 的座位图：\n\n"
            f"{formatted_display}\n\n"
            f"说明：[✅]=空座，[❌]=已占"
        )

        return {"messages": [message.strip()]}

    finally:
        session.close()

class BookingSchema(BaseModel):
    name: str = Field(..., description="乘客姓名")
    phone: str = Field(..., description="手机号")
    email: str = Field(..., description="电子邮箱")
    flight_number: str = Field(..., description="航班号")
    seat_number: str = Field(..., description="座位号")

@tool(args_schema=BookingSchema)
def create_booking(name: str, phone: str, email: str, flight_number: str, seat_number: str):
    """创建航班预订（若乘客不存在则自动创建）。"""
    session = SessionLocal()
    try:
        passenger = session.query(Passenger).filter_by(name=name, phone=phone).first()
        if not passenger:
            account_number = ''.join(random.choices(string.digits, k=10))
            passenger = Passenger(name=name, phone=phone, email=email)
            passenger.account_number = account_number
            session.add(passenger)
            session.flush()

        # 查找航班
        flight = session.query(Flight).filter_by(flight_number=flight_number).first()
        if not flight:
            return {"messages": [f"未找到航班号 {flight_number}。"]}

        # 查找座位
        seat = session.query(Seat).filter_by(flight_id=flight.flight_id, seat_number=seat_number).first()
        if not seat:
            return {"messages": [f"座位 {seat_number} 不存在。"]}
        if seat.booking:
            return {"messages": [f"座位 {seat_number} 已被占用，请重新选择。"]}

        # 创建预订
        confirmation_number = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        booking = Booking(
            passenger=passenger,
            flight=flight,
            seat=seat,
            confirmation_number=confirmation_number
        )
        session.add(booking)
        session.commit()

        return {"messages": [f"预订成功！确认号：{confirmation_number}，乘客：{name}，航班：{flight_number}，座位：{seat_number}"]}
    except Exception as e:
        session.rollback()
        return {"messages": [f"预订失败：{e}"]}
    finally:
        session.close()