"""建消息通知相关表（可重复执行）。

用法：python -m app.db.init_notify
"""

from app.db.base import Base
from app.db.session import engine
from app.models.notify import NotifyChannel, NotifyDelivery


def main() -> None:
    Base.metadata.create_all(
        bind=engine, tables=[NotifyChannel.__table__, NotifyDelivery.__table__]
    )
    print("消息通知表已就绪：notify_channels / notify_deliveries")


if __name__ == "__main__":
    main()
