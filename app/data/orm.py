from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.domain.hook import HookFormula
from app.domain.performance import PerformanceRecord
from app.domain.video import Platform


class Base(DeclarativeBase):
    """Общая база для всех ORM-моделей (metadata для create_all/миграций)."""


class PerformanceRow(Base):
    """ORM-строка метрик видео.

    Отдельно от domain PerformanceRecord (§3): тут SQL-типы, суррогатный PK
    и индексы под запрос петли (топ по retention_3s с фильтром по формуле/платформе).
    Домен про это не знает - маппинг руками через from_domain/to_domain.
    """

    __tablename__ = "performance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    video_id: Mapped[str] = mapped_column(String(64), index=True)
    formula: Mapped[str] = mapped_column(String(32), index=True)
    hook_text: Mapped[str] = mapped_column(String)
    platform: Mapped[str] = mapped_column(String(16), index=True)
    # метрики опциональны: строка создаётся при публикации, n8n дозаполняет позже
    retention_3s: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    retention_full: Mapped[float | None] = mapped_column(Float, nullable=True)
    ctr: Mapped[float | None] = mapped_column(Float, nullable=True)
    views: Mapped[int | None] = mapped_column(Integer, nullable=True)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    @classmethod
    def from_domain(cls, rec: PerformanceRecord) -> "PerformanceRow":
        return cls(
            video_id=rec.video_id,
            formula=rec.formula.value,
            hook_text=rec.hook_text,
            platform=rec.platform.value,
            retention_3s=rec.retention_3s,
            retention_full=rec.retention_full,
            ctr=rec.ctr,
            views=rec.views,
            captured_at=rec.captured_at,
        )

    def to_domain(self) -> PerformanceRecord:
        return PerformanceRecord(
            video_id=self.video_id,
            formula=HookFormula(self.formula),
            hook_text=self.hook_text,
            platform=Platform(self.platform),
            retention_3s=self.retention_3s,
            retention_full=self.retention_full,
            ctr=self.ctr,
            views=self.views,
            captured_at=self.captured_at,
        )
