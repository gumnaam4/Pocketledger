from pathlib import Path
import pandas as pd


def export_excel(output_path: Path, sheets: dict[str, list[dict]]) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        for sheet_name, records in sheets.items():
            df = pd.DataFrame(records)
            df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
            worksheet = writer.sheets[sheet_name[:31]]
            for column in worksheet.columns:
                letter = column[0].column_letter
                max_length = max(len(str(cell.value or "")) for cell in column)
                worksheet.column_dimensions[letter].width = min(max(max_length + 2, 12), 45)
    return output_path
