"""Create the database and fill it with a small, realistic sample.

    python -m scripts.seed_db            # add sample rows if the table is empty
    python -m scripts.seed_db --reset    # drop everything first

The numbers are modelled on a mid-size Nepali broiler operation: a few sheds,
a 35-42 day cycle, mortality concentrated in the first week.
"""

from __future__ import annotations

import argparse
import asyncio
import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from core.db.models import (
    Alert,
    AlertSeverity,
    DetectionRecord,
    Farm,
    Flock,
    FlockStage,
    HealthRecord,
    HealthStatus,
    SegmentationSession,
    SourceType,
)
from core.db.session import SessionLocal, engine, init_db
from core.lib.models import Base

random.seed(7)

NOW = datetime.now(UTC)


async def reset() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)


def build_rows() -> tuple[list, list, list, list, list]:
    farm = Farm(
        name="Khor Poultry Farm",
        location="Bharatpur, Chitwan",
        owner_name="Ram Bahadur Thapa",
        shed_count=3,
    )

    flocks = [
        Flock(
            farm=farm,
            name="Batch 2026-11A",
            shed_label="Shed 1",
            breed="Cobb 500",
            stage=FlockStage.FINISHING,
            placed_on=NOW - timedelta(days=33),
            initial_count=2000,
            current_count=1918,
            mortality_count=82,
        ),
        Flock(
            farm=farm,
            name="Batch 2026-12B",
            shed_label="Shed 2",
            breed="Ross 308",
            stage=FlockStage.GROWING,
            placed_on=NOW - timedelta(days=18),
            initial_count=1500,
            current_count=1461,
            mortality_count=39,
        ),
        Flock(
            farm=farm,
            name="Batch 2026-12C",
            shed_label="Shed 3",
            breed="Cobb 500",
            stage=FlockStage.BROODING,
            placed_on=NOW - timedelta(days=5),
            initial_count=1800,
            current_count=1772,
            mortality_count=28,
        ),
    ]

    detections: list[DetectionRecord] = []

    for index in range(24):
        flock = flocks[index % len(flocks)]
        found = index % 7 != 0  # roughly one empty frame in seven
        count = random.randint(4, 28) if found else 0

        detections.append(
            DetectionRecord(
                flock=flock,
                is_chicken=found,
                chicken_count=count,
                top_confidence=round(random.uniform(0.74, 0.97), 4) if found else 0.0,
                source=SourceType.CAMERA if index % 3 else SourceType.GALLERY,
                image_width=1280,
                image_height=720,
                boxes=[
                    {
                        "label": "chicken",
                        "class_id": 0,
                        "confidence": round(random.uniform(0.6, 0.97), 4),
                        "box": {
                            "x1": random.uniform(0, 600),
                            "y1": random.uniform(0, 300),
                            "x2": random.uniform(620, 1270),
                            "y2": random.uniform(320, 710),
                        },
                        "is_chicken": True,
                        "is_dead": False,
                        "box_area_ratio": round(random.uniform(0.01, 0.18), 6),
                    }
                    for _ in range(min(count, 3))
                ],
                inference_ms=round(random.uniform(45, 190), 2),
                created_at=NOW - timedelta(hours=index * 7),
            )
        )

    sessions = [
        SegmentationSession(
            flock=None,
            source=SourceType.STREAM,
            started_at=NOW - timedelta(days=day, minutes=12),
            ended_at=NOW - timedelta(days=day),
            total_frames=frames,
            total_detections=frames * objects,
            avg_objects_per_frame=float(objects),
            peak_objects=objects + random.randint(2, 6),
            avg_fps=round(random.uniform(8.5, 14.5), 2),
            summary={"elapsed_seconds": round(frames / 12, 1)},
        )
        for day, frames, objects in ((1, 860, 14), (3, 1240, 19), (6, 540, 11))
    ]

    health_records: list[HealthRecord] = []

    for index in range(15):
        flock = flocks[index % len(flocks)]
        score = round(random.uniform(58, 94), 1)
        status = (
            HealthStatus.HEALTHY
            if score >= 80
            else HealthStatus.AT_RISK
            if score >= 65
            else HealthStatus.SICK
        )
        assessed = random.randint(8, 30)
        sick = round(assessed * (1 - score / 100) * 0.6)
        at_risk = round(assessed * (1 - score / 100) * 0.4)

        health_records.append(
            HealthRecord(
                flock=flock,
                status=status,
                score=score,
                confidence=round(random.uniform(0.6, 0.92), 3),
                birds_assessed=assessed,
                healthy_count=max(0, assessed - sick - at_risk),
                at_risk_count=at_risk,
                sick_count=sick,
                indicators={
                    "posture": round(random.uniform(0.5, 0.99), 3),
                    "plumage": round(random.uniform(0.5, 0.99), 3),
                    "activity": round(random.uniform(0.4, 0.98), 3),
                    "comb_colour": round(random.uniform(0.5, 0.99), 3),
                    "crowding": round(random.uniform(0.4, 0.95), 3),
                },
                model_version="placeholder-0.1",
                source=SourceType.CAMERA,
                note="Sample row. Replace once the trained health model is in place.",
                created_at=NOW - timedelta(hours=index * 11),
            )
        )

    alerts = [
        Alert(
            flock=flocks[0],
            severity=AlertSeverity.WARNING,
            title="Mortality above target",
            body="Shed 1 is at 4.1% cumulative mortality on day 33, against a 3.5% target.",
            source_feature="health",
        ),
        Alert(
            flock=flocks[2],
            severity=AlertSeverity.CRITICAL,
            title="Crowding detected in Shed 3",
            body="Live segmentation counted 24 birds per frame near the feeder for 6 minutes.",
            source_feature="segmentation",
        ),
        Alert(
            flock=flocks[1],
            severity=AlertSeverity.INFO,
            title="Vaccination due",
            body="Gumboro booster is due for Batch 2026-12B tomorrow.",
            source_feature="system",
            is_read=True,
        ),
    ]

    return [farm], flocks, detections + [], sessions + health_records, alerts


async def seed(force: bool) -> None:
    await init_db()

    async with SessionLocal() as db:
        existing = await db.scalar(select(func.count()).select_from(Farm))

        if existing and not force:
            print(f"Database already has {existing} farm(s). Use --reset to rebuild.")
            return

        farms, flocks, detections, mixed, alerts = build_rows()

        db.add_all(farms)
        db.add_all(flocks)
        db.add_all(detections)
        db.add_all(mixed)
        db.add_all(alerts)

        await db.commit()

    print("Seeded:")
    print(f"  farms                 {len(farms)}")
    print(f"  flocks                {len(flocks)}")
    print(f"  detection_record      {len(detections)}")
    print(f"  segmentation + health {len(mixed)}")
    print(f"  alerts                {len(alerts)}")


async def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the Khor Guard database.")
    parser.add_argument("--reset", action="store_true", help="Drop all tables first.")
    args = parser.parse_args()

    if args.reset:
        await reset()

    await seed(force=args.reset)


if __name__ == "__main__":
    asyncio.run(main())
