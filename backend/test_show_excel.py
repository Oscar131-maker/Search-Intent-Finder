import pandas as pd

df = pd.read_excel(r'c:\Users\Lenovo\Downloads\Analisis_SEO_Keywords (2).xlsx', sheet_name='Análisis SEO')

print("=== MUESTRA DE DATOS (primeras 5 keywords) ===\n")
for i, row in df.head(5).iterrows():
    kw = row["Keyword"]
    ic = row["Intención Clásica"]
    ie = row["Intención Específica"]
    va = row["Verbo de Acción"]
    po = row["Público Objetivo"]
    cs = row["Clúster Semántico"]
    fc = row["Formato de Contenido"]
    ju = str(row["Justificación"])[:300]
    sf = str(row["SERP Features"])[:100]
    paa = str(row["People Also Ask"])[:200]
    top = str(row["Top 5 URLs"])[:200]
    go = row["Grupo Overlap (Dominios)"]

    print(f"KEYWORD: {kw}")
    print(f"  Intención Clásica: {ic}")
    print(f"  Intención Específica: {ie}")
    print(f"  Verbo de Acción: {va}")
    print(f"  Público Objetivo: {po}")
    print(f"  Clúster Semántico: {cs}")
    print(f"  Formato de Contenido: {fc}")
    print(f"  Grupo Overlap: {go}")
    print(f"  SERP Features: {sf}")
    print(f"  People Also Ask: {paa}")
    print(f"  Top 5 URLs: {top}")
    print(f"  Justificación: {ju}")
    print()

print("\n=== ESTADÍSTICAS GENERALES ===")
print(f"Total keywords: {len(df)}")
print(f"Intenciones: {df['Intención Clásica'].value_counts().to_dict()}")
print(f"Verbos: {df['Verbo de Acción'].value_counts().to_dict()}")
print(f"Públicos: {df['Público Objetivo'].value_counts().to_dict()}")
print(f"Clústeres únicos: {df['Clúster Semántico'].nunique()}")
print(f"Grupos overlap únicos: {df['Grupo Overlap (Dominios)'].nunique()}")
