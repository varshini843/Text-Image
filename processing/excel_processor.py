import pandas as pd
from io import BytesIO

def extract_text_from_excel(excel_file_or_bytes):
    if isinstance(excel_file_or_bytes, bytes):
        excel_file = BytesIO(excel_file_or_bytes)
    else:
        excel_file = excel_file_or_bytes
        
    # Read all sheets
    df_dict = pd.read_excel(excel_file, sheet_name=None)
    full_text = []
    
    for sheet_name, df in df_dict.items():
        full_text.append(f"### EXCEL SHEET: {sheet_name}")
        if df.empty:
            full_text.append("(Empty Sheet)")
        else:
            # Limit to first 100 rows per sheet to prevent context overflow
            subset = df.head(100)
            full_text.append(subset.to_markdown(index=False))
        full_text.append("\n" + "="*20 + "\n")
        
    return "\n".join(full_text), []
