from sqlalchemy import BigInteger, Column, ForeignKey, Table

from app.model.base import Base

# Association table linking anomalies to the logs that contributed to them.
# Many-to-many: one anomaly is derived from many logs, and one log can feed
# into several anomalies. Kept as a bare Table (no model class) since it carries
# no data of its own beyond the two foreign keys, which together form the PK.
anomaly_log = Table(
    "anomaly_log",
    Base.metadata,
    Column(
        "anomaly_id",
        ForeignKey("anomalies.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "log_id",
        BigInteger,
        ForeignKey("logs.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)
