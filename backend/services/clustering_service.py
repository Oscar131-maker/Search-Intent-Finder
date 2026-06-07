from typing import Dict, List, Set, Tuple
from config import OVERLAP_THRESHOLD


def jaccard_similarity(set_a: Set[str], set_b: Set[str]) -> float:
    """Calcula la similitud de Jaccard entre dos conjuntos de dominios."""
    if not set_a or not set_b:
        return 0.0
    intersection = len(set_a.intersection(set_b))
    union = len(set_a.union(set_b))
    return intersection / union if union > 0 else 0.0


def build_overlap_matrix(
    keywords_data: List[Dict]
) -> Dict[str, Dict[str, float]]:
    """
    Construye una matriz de overlap (Jaccard) entre todos los pares de keywords.
    keywords_data: lista de dicts con 'keyword' y 'top_10_domains' (set).
    """
    matrix = {}
    for i, kw_a in enumerate(keywords_data):
        key_a = kw_a["keyword"]
        matrix[key_a] = {}
        for j, kw_b in enumerate(keywords_data):
            key_b = kw_b["keyword"]
            if i == j:
                matrix[key_a][key_b] = 1.0
            elif j < i and key_b in matrix and key_a in matrix[key_b]:
                matrix[key_a][key_b] = matrix[key_b][key_a]
            else:
                similarity = jaccard_similarity(
                    kw_a.get("top_10_domains", set()),
                    kw_b.get("top_10_domains", set())
                )
                matrix[key_a][key_b] = similarity
    return matrix


def cluster_by_overlap(
    keywords_data: List[Dict],
    threshold: float = None
) -> List[List[str]]:
    """
    Agrupa keywords por overlap de dominios usando un algoritmo greedy.
    Si dos keywords comparten >= threshold de dominios, van al mismo grupo.
    Usa Union-Find para agrupar transitivamente.
    """
    if threshold is None:
        threshold = OVERLAP_THRESHOLD

    n = len(keywords_data)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x, y):
        px, py = find(x), find(y)
        if px != py:
            parent[px] = py

    # Comparar todos los pares
    for i in range(n):
        domains_i = keywords_data[i].get("top_10_domains", set())
        for j in range(i + 1, n):
            domains_j = keywords_data[j].get("top_10_domains", set())
            sim = jaccard_similarity(domains_i, domains_j)
            if sim >= threshold:
                union(i, j)

    # Agrupar por componente
    groups = {}
    for i in range(n):
        root = find(i)
        if root not in groups:
            groups[root] = []
        groups[root].append(keywords_data[i]["keyword"])

    return list(groups.values())


def assign_overlap_groups(
    keywords_data: List[Dict],
    threshold: float = None
) -> Dict[str, int]:
    """
    Asigna un número de grupo de overlap a cada keyword.
    Retorna dict {keyword: group_number}
    """
    clusters = cluster_by_overlap(keywords_data, threshold)
    keyword_to_group = {}
    for group_idx, keywords in enumerate(clusters, 1):
        for kw in keywords:
            keyword_to_group[kw] = group_idx
    return keyword_to_group


def cluster_for_pillars(
    keywords_data: List[Dict],
    threshold: float = 0.25
) -> List[List[str]]:
    """
    Agrupa keywords con threshold bajo para detectar Páginas Pilar.
    Un threshold de 0.25 significa que basta compartir ~3 dominios de 10
    para considerar que pertenecen al mismo tema pilar.
    Retorna lista de listas de keywords.
    DEPRECATED: Usar cluster_for_pillars_tiered() para mejores resultados.
    """
    return cluster_by_overlap(keywords_data, threshold)


def _best_merge_candidate(
    singleton_kw: str,
    singleton_domains: Set[str],
    groups: List[List[str]],
    kw_domains: Dict[str, Set[str]],
    min_threshold: float = 0.08,
) -> int:
    """
    Encuentra el grupo más cercano para fusionar una keyword solitaria.
    Calcula el Jaccard promedio entre la keyword y todas las del grupo candidato.
    Retorna el índice del mejor grupo, o -1 si ninguno supera min_threshold.
    """
    best_idx = -1
    best_score = min_threshold  # mínimo para considerar fusión

    for idx, group in enumerate(groups):
        if len(group) == 0:
            continue
        # Calcular Jaccard promedio con el grupo
        scores = []
        for gkw in group:
            g_domains = kw_domains.get(gkw, set())
            scores.append(jaccard_similarity(singleton_domains, g_domains))
        avg_score = sum(scores) / len(scores) if scores else 0.0
        # También considerar el máximo individual (si al menos 1 keyword del grupo
        # tiene buen overlap, es señal suficiente)
        max_score = max(scores) if scores else 0.0
        combined = (avg_score + max_score) / 2  # balance entre avg y max

        if combined > best_score:
            best_score = combined
            best_idx = idx

    return best_idx


def cluster_for_pillars_tiered(
    keywords_data: List[Dict],
    primary_threshold: float = 0.15,
    merge_threshold: float = 0.08,
    max_group_size: int = 20,
) -> List[List[str]]:
    """
    Clustering escalonado para Páginas Pilar.

    Pasada 1: Agrupa con threshold primario (0.15 ≈ compartir ~2 dominios de 10).
    Pasada 2: Intenta fusionar grupos solitarios (1 keyword) con su grupo
              más cercano si superan merge_threshold (0.08 ≈ compartir ~1 dominio).

    max_group_size limita el tamaño de grupo para que el prompt LLM no sea excesivo.

    Retorna lista de listas de keywords.
    """
    # Construir lookup de dominios
    kw_domains: Dict[str, Set[str]] = {}
    for entry in keywords_data:
        kw_domains[entry["keyword"]] = entry.get("top_10_domains", set())

    # Pasada 1: clustering con threshold primario
    groups = cluster_by_overlap(keywords_data, primary_threshold)

    # Separar solitarios de grupos multi-keyword
    multi_groups = [g for g in groups if len(g) > 1]
    singletons = [g[0] for g in groups if len(g) == 1]

    if not singletons or not multi_groups:
        # Si no hay solitarios o no hay grupos multi, devolver tal cual
        return groups

    # Pasada 2: intentar fusionar solitarios con su grupo más cercano
    merged_count = 0
    remaining_singletons = []

    for skw in singletons:
        s_domains = kw_domains.get(skw, set())
        best_idx = _best_merge_candidate(
            skw, s_domains, multi_groups, kw_domains, merge_threshold
        )
        if best_idx >= 0 and len(multi_groups[best_idx]) < max_group_size:
            multi_groups[best_idx].append(skw)
            merged_count += 1
        else:
            remaining_singletons.append(skw)

    # Pasada 3: intentar fusionar solitarios restantes entre sí
    if len(remaining_singletons) > 1:
        # Crear datos con formato para cluster_by_overlap
        singleton_data = [
            {"keyword": kw, "top_10_domains": kw_domains.get(kw, set())}
            for kw in remaining_singletons
        ]
        singleton_groups = cluster_by_overlap(singleton_data, merge_threshold)
        final_groups = multi_groups + singleton_groups
    else:
        final_groups = multi_groups + [[s] for s in remaining_singletons]

    return final_groups
