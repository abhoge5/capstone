from datetime import timezone

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.netpulse_models import DeviceAnalytics, DeviceAlertCount, DeviceTypeAnalytics, LatestDeviceAlert


class AnalyticsRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def device_analytics(self) -> DeviceAnalytics:
        total, online, offline = self._session.execute(select(
            func.count(DeviceRow.device_id),
            func.coalesce(func.sum(case((DeviceRow.status == "online", 1), else_=0)), 0),
            func.coalesce(func.sum(case((DeviceRow.status == "offline", 1), else_=0)), 0),
        )).one()
        grouped = self._session.execute(
            select(DeviceRow.device_type, DeviceRow.status, func.count(DeviceRow.device_id))
            .where(or_(DeviceRow.status == "online", DeviceRow.status == "offline"))
            .group_by(DeviceRow.device_type, DeviceRow.status)
            .order_by(DeviceRow.device_type, DeviceRow.status)
        ).all()
        type_counts: dict[str, dict[str, int]] = {}
        for device_type, status, count in grouped:
            counts = type_counts.setdefault(device_type, {"online": 0, "offline": 0})
            counts[status] = count

        alert_count = func.count(AlertRow.id)
        per_device = self._session.execute(
            select(DeviceRow.device_id, DeviceRow.name, alert_count.label("alert_count"))
            .outerjoin(AlertRow, DeviceRow.device_id == AlertRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .order_by(DeviceRow.device_id)
        ).all()
        repeated = self._session.execute(
            select(DeviceRow.device_id, DeviceRow.name, alert_count.label("alert_count"))
            .join(AlertRow, DeviceRow.device_id == AlertRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .having(alert_count > 1)
            .order_by(alert_count.desc(), DeviceRow.device_id)
        ).all()
        ranked_alerts = select(
            AlertRow.id, AlertRow.device_id, AlertRow.message, AlertRow.timestamp,
            func.row_number().over(
                partition_by=AlertRow.device_id,
                order_by=(AlertRow.timestamp.desc(), AlertRow.id.desc()),
            ).label("position"),
        ).subquery()
        latest = self._session.execute(
            select(ranked_alerts.c.id, ranked_alerts.c.device_id, DeviceRow.name,
                   ranked_alerts.c.message, ranked_alerts.c.timestamp)
            .join(DeviceRow, and_(DeviceRow.device_id == ranked_alerts.c.device_id, ranked_alerts.c.position == 1))
            .order_by(ranked_alerts.c.timestamp.desc(), ranked_alerts.c.id.desc())
        ).all()
        return DeviceAnalytics(
            total_devices=total, online_devices=online, offline_devices=offline,
            by_type=[DeviceTypeAnalytics(device_type=device_type, **counts) for device_type, counts in type_counts.items()],
            total_alerts=self._session.scalar(select(func.count(AlertRow.id))) or 0,
            alerts_per_device=[DeviceAlertCount(**row._mapping) for row in per_device],
            repeated_alert_devices=[DeviceAlertCount(**row._mapping) for row in repeated],
            latest_alerts=[LatestDeviceAlert(
                id=row.id, device_id=row.device_id, name=row.name, message=row.message,
                timestamp=row.timestamp if row.timestamp.tzinfo else row.timestamp.replace(tzinfo=timezone.utc),
            ) for row in latest],
        )