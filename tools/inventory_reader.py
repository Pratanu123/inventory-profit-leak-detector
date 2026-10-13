
import csv
from pathlib import Path
from typing import Type

from crewai.tools import BaseTool
from pydantic import BaseModel, Field


class InventoryReaderInput(BaseModel):
    """Input schema for the inventory reader."""

    confirm: str = Field(
        default="read",
        description="Use 'read' to load the inventory CSV.",
    )


class InventoryReaderTool(BaseTool):
    name: str = "Read Inventory CSV"
    description: str = (
        "Read product inventory records from the project's "
        "data/inventory.csv file. Returns the CSV contents."
    )
    args_schema: Type[BaseModel] = InventoryReaderInput

    def _run(self, confirm: str = "read") -> str:
        project_root = Path(__file__).resolve().parent.parent
        csv_path = project_root / "data" / "inventory.csv"

        if not csv_path.exists():
            return f"ERROR: Inventory file not found at {csv_path}"

        with csv_path.open(
            "r", newline="", encoding="utf-8-sig"
        ) as file:
            rows = list(csv.DictReader(file))

        if not rows:
            return "ERROR: The inventory CSV contains no records."

        return "\n".join(
            ", ".join(f"{key}: {value}" for key, value in row.items())
            for row in rows
        )
