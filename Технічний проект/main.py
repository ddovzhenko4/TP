from __future__ import annotations
import sqlite3
from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass
class User:
    userId: int
    name: str
    email: str
    phone: int
    password: str
    is_authenticated: bool = field(default=False, repr=False)
    is_banned: bool = field(default=False, repr=False)

    def login(self, email: str, password: str) -> bool:
        if not self.is_banned and self.email == email and self.password == password:
            self.is_authenticated = True
            return True
        return False

    def logout(self) -> None:
        self.is_authenticated = False

    def updateProfile(self, name: Optional[str] = None, phone: Optional[int] = None) -> None:
        if name:
            self.name = name
        if phone:
            self.phone = phone

    def rateUser(self, reviewId: int, rating: int, comment: str, car: Optional[Car] = None) -> Review:
        return Review(
            reviewId=reviewId,
            rating=max(1, min(5, rating)),
            comment=comment,
            date=date.today(),
            car=car,
        )


@dataclass
class Administrator(User):
    adminLevel: int = 1
    department: str = "Модерація"

    def banUser(self, user: User) -> None:
        user.is_banned = True
        user.is_authenticated = False

    def moderateListing(self, listing: Listing, status: str) -> None:
        listing.changeStatus(status)


@dataclass
class Car:
    brand: str
    model: str
    year: int
    price: float
    mileage: int
    status: str = "available"
    carId: Optional[int] = None

    def updateInfo(
        self,
        price: Optional[float] = None,
        mileage: Optional[int] = None,
        status: Optional[str] = None,
    ) -> None:
        if price is not None:
            self.price = price
        if mileage is not None:
            self.mileage = mileage
        if status is not None:
            self.status = status


@dataclass
class Listing:
    listingId: int
    title: str
    description: str
    car: Car
    seller: Seller
    viewsCount: int = 0
    status: str = "active"
    dateCreated: date = field(default_factory=date.today)

    def updateDetails(self, title: Optional[str] = None, description: Optional[str] = None) -> None:
        if title:
            self.title = title
        if description:
            self.description = description

    def changeStatus(self, new_status: str) -> None:
        self.status = new_status


@dataclass
class Seller(User):
    rating: float = 5.0
    activeListingsCount: int = 0
    companyName: str = "Приватна особа"
    listings: list[Listing] = field(default_factory=list, repr=False)

    def createListing(self, listingId: int, title: str, description: str, car: Car) -> Listing:
        listing = Listing(
            listingId=listingId,
            title=title,
            description=description,
            car=car,
            seller=self,
        )
        self.listings.append(listing)
        self.activeListingsCount = sum(1 for item in self.listings if item.status == "active")
        return listing

    def editListing(self, listing: Listing, title: Optional[str] = None, description: Optional[str] = None) -> None:
        if listing in self.listings:
            listing.updateDetails(title=title, description=description)

    def deleteListing(self, listing: Listing) -> bool:
        if listing in self.listings:
            listing.changeStatus("deleted")
            self.listings.remove(listing)
            self.activeListingsCount = sum(1 for item in self.listings if item.status == "active")
            return True
        return False


@dataclass
class Review:
    reviewId: int
    rating: int
    comment: str
    date: date = field(default_factory=date.today)
    car: Optional[Car] = None

    def editReview(self, rating: int, comment: str) -> None:
        self.rating = max(1, min(5, rating))
        self.comment = comment
        self.date = date.today()


@dataclass
class Order:
    orderId: int
    buyer: Buyer
    car: Car
    orderDate: date = field(default_factory=date.today)
    totalAmount: float = 0.0
    status: str = "new"

    def __post_init__(self) -> None:
        if self.totalAmount == 0.0:
            self.totalAmount = self.calculateTotal()

    def calculateTotal(self) -> float:
        self.totalAmount = float(self.car.price)
        return self.totalAmount

    def cancelOrder(self) -> None:
        self.status = "cancelled"
        self.car.updateInfo(status="available")


@dataclass
class Payment:
    paymentId: int
    order: Order
    amount: float
    method: str
    status: str = "pending"

    def processPayment(self) -> bool:
        if self.amount <= 0 or self.order.status == "cancelled":
            self.status = "failed"
            return False
        self.status = "completed"
        self.order.status = "confirmed"
        self.order.car.updateInfo(status="reserved")
        return True

    def refund(self) -> bool:
        if self.status != "completed":
            return False
        self.status = "refunded"
        self.order.cancelOrder()
        return True


@dataclass
class Buyer(User):
    favoriteListings: list[Listing] = field(default_factory=list, repr=False)
    savedSearches: str = ""

    def searchCars(
        self,
        listings: list[Listing],
        brand: Optional[str] = None,
        max_price: Optional[float] = None,
        year_from: Optional[int] = None,
    ) -> list[Listing]:
        results: list[Listing] = []
        for item in listings:
            if item.status != "active":
                continue
            if brand and item.car.brand.lower() != brand.lower():
                continue
            if max_price is not None and item.car.price > max_price:
                continue
            if year_from is not None and item.car.year < year_from:
                continue
            item.viewsCount += 1
            results.append(item)
        return results

    def addToFavorites(self, listing: Listing) -> None:
        if listing not in self.favoriteListings:
            self.favoriteListings.append(listing)

    def createOrder(self, orderId: int, car: Car) -> Order:
        if car.status != "available":
            raise ValueError("Автомобіль вже заброньовано або продано.")
        return Order(orderId=orderId, buyer=self, car=car)


class AutoCatalogDatabase:
    def __init__(self, db_path: str = "automatch.db") -> None:
        self.conn = sqlite3.connect(db_path)
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self._create_tables()

    def _create_tables(self) -> None:
        cur = self.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS Users (
                user_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                phone INTEGER NOT NULL,
                password TEXT NOT NULL,
                role TEXT NOT NULL,
                is_banned INTEGER DEFAULT 0
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS Cars (
                car_id INTEGER PRIMARY KEY AUTOINCREMENT,
                brand TEXT NOT NULL,
                model TEXT NOT NULL,
                year INTEGER NOT NULL,
                price REAL NOT NULL,
                mileage INTEGER NOT NULL,
                status TEXT DEFAULT 'available'
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS Listings (
                listing_id INTEGER PRIMARY KEY,
                seller_id INTEGER NOT NULL,
                car_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT,
                views_count INTEGER DEFAULT 0,
                status TEXT DEFAULT 'active',
                date_created TEXT NOT NULL,
                FOREIGN KEY (seller_id) REFERENCES Users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (car_id) REFERENCES Cars(car_id) ON DELETE CASCADE
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS Orders (
                order_id INTEGER PRIMARY KEY,
                buyer_id INTEGER NOT NULL,
                car_id INTEGER NOT NULL,
                order_date TEXT NOT NULL,
                total_amount REAL NOT NULL,
                status TEXT NOT NULL,
                FOREIGN KEY (buyer_id) REFERENCES Users(user_id),
                FOREIGN KEY (car_id) REFERENCES Cars(car_id)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS Payments (
                payment_id INTEGER PRIMARY KEY,
                order_id INTEGER UNIQUE NOT NULL,
                amount REAL NOT NULL,
                method TEXT NOT NULL,
                status TEXT NOT NULL,
                FOREIGN KEY (order_id) REFERENCES Orders(order_id) ON DELETE CASCADE
            )
        """)
        self.conn.commit()

    def save_user(self, user: User) -> None:
        role = type(user).__name__
        self.conn.execute(
            """
            INSERT OR REPLACE INTO Users (user_id, name, email, phone, password, role, is_banned)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user.userId, user.name, user.email, user.phone, user.password, role, int(user.is_banned)),
        )
        self.conn.commit()

    def save_car(self, car: Car) -> int:
        cur = self.conn.cursor()
        if car.carId is None:
            cur.execute(
                """
                INSERT INTO Cars (brand, model, year, price, mileage, status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (car.brand, car.model, car.year, car.price, car.mileage, car.status),
            )
            car.carId = cur.lastrowid
        else:
            cur.execute(
                """
                UPDATE Cars SET brand=?, model=?, year=?, price=?, mileage=?, status=?
                WHERE car_id=?
                """,
                (car.brand, car.model, car.year, car.price, car.mileage, car.status, car.carId),
            )
        self.conn.commit()
        return int(car.carId)

    def save_listing(self, listing: Listing) -> None:
        car_id = self.save_car(listing.car)
        self.conn.execute(
            """
            INSERT OR REPLACE INTO Listings
            (listing_id, seller_id, car_id, title, description, views_count, status, date_created)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                listing.listingId,
                listing.seller.userId,
                car_id,
                listing.title,
                listing.description,
                listing.viewsCount,
                listing.status,
                listing.dateCreated.isoformat(),
            ),
        )
        self.conn.commit()

    def save_order_and_payment(self, order: Order, payment: Payment) -> None:
        car_id = self.save_car(order.car)
        self.conn.execute(
            """
            INSERT OR REPLACE INTO Orders (order_id, buyer_id, car_id, order_date, total_amount, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (order.orderId, order.buyer.userId, car_id, order.orderDate.isoformat(), order.totalAmount, order.status),
        )
        self.conn.execute(
            """
            INSERT OR REPLACE INTO Payments (payment_id, order_id, amount, method, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (payment.paymentId, order.orderId, payment.amount, payment.method, payment.status),
        )
        self.conn.commit()

    def get_active_orders_report(self) -> list[tuple]:
        query = """
            SELECT O.order_id, U.name, C.brand || ' ' || C.model, O.total_amount, P.status
            FROM Orders O
            INNER JOIN Users U ON O.buyer_id = U.user_id
            INNER JOIN Cars C ON O.car_id = C.car_id
            LEFT JOIN Payments P ON P.order_id = O.order_id
        """
        return self.conn.execute(query).fetchall()

    def close(self) -> None:
        self.conn.close()


if __name__ == "__main__":
    db = AutoCatalogDatabase("automatch.db")
    try:
        admin = Administrator(1, "Олена Коваль", "admin@automatch.ua", 380671112233, "admin123", adminLevel=2)
        seller = Seller(2, "Ігор Мельник", "igor@auto.ua", 380501234567, "pass1", companyName="AutoCity")
        buyer = Buyer(3, "Дмитро Довженко", "dmytro@mail.ua", 380931234567, "pass2", savedSearches="Toyota, до 18000$")

        for u in (admin, seller, buyer):
            db.save_user(u)

        car1 = Car(brand="Toyota", model="Camry", year=2019, price=17500.0, mileage=84000)
        listing1 = seller.createListing(101, "Toyota Camry 2.5 Prestige", "Офіційне авто, один власник", car1)
        admin.moderateListing(listing1, "active")
        db.save_listing(listing1)

        if buyer.login("dmytro@mail.ua", "pass2"):
            found = buyer.searchCars([listing1], brand="Toyota", max_price=18000)
            buyer.addToFavorites(found[0])
            order = buyer.createOrder(501, found[0].car)
            payment = Payment(paymentId=901, order=order, amount=500.0, method="Картка (завдаток)")
            payment.processPayment()
            db.save_order_and_payment(order, payment)

            for row in db.get_active_orders_report():
                print(f"Замовлення #{row[0]} | Покупець: {row[1]} | Авто: {row[2]} | Сума: {row[3]}$ | Оплата: {row[4]}")
    finally:
        db.close()