from sqlalchemy import create_engine, Column, Integer, String, DateTime, ForeignKey, UniqueConstraint, Enum
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from enum import Enum as PyEnum
import random, string, datetime

Base = declarative_base()


class FlightStatus(PyEnum):
    ON_TIME = "on time"
    DELAYED = "delayed"
    CANCELLED = "cancelled"
    BOARDING = "boarding"


class Passenger(Base):
    __tablename__ = "passengers"
    passenger_id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    account_number = Column(String(50), unique=True, nullable=False)
    phone = Column(String(20), nullable=True)
    email = Column(String(100), nullable=True)

    bookings = relationship("Booking", back_populates="passenger")

    def __init__(self, name, phone=None, email=None):
        self.name = name
        self.phone = phone
        self.email = email
        self.account_number = ''.join(random.choices(string.digits, k=10))


class Aircraft(Base):
    __tablename__ = "aircrafts"
    aircraft_id = Column(Integer, primary_key=True, autoincrement=True)
    model = Column(String(50), nullable=False)
    total_seats = Column(Integer, nullable=False)

    flights = relationship("Flight", back_populates="aircraft")

class Flight(Base):
    __tablename__ = "flights"
    flight_id = Column(Integer, primary_key=True, autoincrement=True)
    flight_number = Column(String(20), unique=True, nullable=False)
    departure = Column(String(100), nullable=False)
    destination = Column(String(100), nullable=False)
    departure_time = Column(DateTime(timezone=True), nullable=False)
    arrival_time = Column(DateTime(timezone=True), nullable=False)
    gate = Column(String(10), nullable=True)
    status = Column(Enum(FlightStatus), default=FlightStatus.ON_TIME)

    aircraft_id = Column(Integer, ForeignKey("aircrafts.aircraft_id"))
    aircraft = relationship("Aircraft", back_populates="flights")

    seats = relationship("Seat", back_populates="flight", cascade="all, delete-orphan")
    bookings = relationship("Booking", back_populates="flight", cascade="all, delete-orphan")

    def set_times(self, dep_time: datetime.datetime, arr_time: datetime.datetime):
        self.departure_time = dep_time.replace(second=0, microsecond=0)
        self.arrival_time = arr_time.replace(second=0, microsecond=0)


class Seat(Base):
    __tablename__ = "seats"
    seat_id = Column(Integer, primary_key=True, autoincrement=True)
    flight_id = Column(Integer, ForeignKey("flights.flight_id"))
    seat_number = Column(String(10), nullable=False)

    flight = relationship("Flight", back_populates="seats")
    booking = relationship("Booking", back_populates="seat", uselist=False)


class Booking(Base):
    __tablename__ = "bookings"
    booking_id = Column(Integer, primary_key=True, autoincrement=True)
    passenger_id = Column(Integer, ForeignKey("passengers.passenger_id"))
    flight_id = Column(Integer, ForeignKey("flights.flight_id"))
    seat_id = Column(Integer, ForeignKey("seats.seat_id"))
    confirmation_number = Column(String(20), unique=True, nullable=False)

    passenger = relationship("Passenger", back_populates="bookings")
    flight = relationship("Flight", back_populates="bookings")
    seat = relationship("Seat", back_populates="booking")

    __table_args__ = (
        UniqueConstraint("flight_id", "seat_id", name="uniq_flight_seat"),
        UniqueConstraint("flight_id", "passenger_id", name="uniq_flight_passenger"),
    )


DATABASE_URI = 'mysql+pymysql://root:123456@localhost:3306/airline_system?charset=utf8mb4'
engine = create_engine(DATABASE_URI, echo=True, future=True)
Base.metadata.create_all(engine)
Session = sessionmaker(bind=engine)
