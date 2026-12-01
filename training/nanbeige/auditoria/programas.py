"""Soluciones de referencia originales con control de flujo y entradas de lista."""
PROGRAMS_WITH_LISTS = (
    ("python", "sumar_negativos", "Implementa sumar_negativos(xs). Suma únicamente los enteros negativos de una lista. Una lista vacía debe dar cero.",
     """def sumar_negativos(xs):
    total = 0
    for x in xs:
        if x < 0:
            total += x
    return total""", [([],0), ([-5,4,-1,0],-6), ([3,8],0), ([-1,-1],-2)]),
    ("python", "sin_repetidos", "Corrige una deduplicación que ordena la entrada. Implementa sin_repetidos(xs) para conservar solo la primera aparición de cada elemento en el orden original.",
     """def sin_repetidos(xs):
    seen = set()
    result = []
    for x in xs:
        if x not in seen:
            seen.add(x)
            result.append(x)
    return result""", [([],[]), ([3,1,3,2,1],[3,1,2]), ([7,7],[7]), ([-1,0,-1],[-1,0])]),
    ("javascript", "cantidadBalance", "Escribe function cantidadBalance(xs). Devuelve cuántas veces la suma acumulada pasa de menor o igual a cero a estrictamente positiva. La suma arranca en cero.",
     """function cantidadBalance(xs) {
  let sum = 0, crossings = 0;
  for (const x of xs) {
    const next = sum + x;
    if (sum <= 0 && next > 0) crossings++;
    sum = next;
  }
  return crossings;
}""", [([],0), ([1,-2,3],2), ([0,-1,1],0), ([2,3,-1],1)]),
    ("javascript", "ventanasCompletas", "Escribe function ventanasCompletas(xs). Cuenta los pares de elementos consecutivos no negativos sin solaparlos. Examina los índices 0 y 1, después 2 y 3, etc. Ignora el último si queda sin pareja.",
     """function ventanasCompletas(xs) {
  let total = 0;
  for (let i = 0; i + 1 < xs.length; i += 2) {
    if (xs[i] >= 0 && xs[i + 1] >= 0) total++;
  }
  return total;
}""", [([],0), ([2],0), ([0,0,9],1), ([2,-1,0,7,11,4],2)]),
    ("kotlin", "contarCambios", "Escribe fun contarCambios(xs: List<Int>): Int. Cuenta cuántos elementos son distintos de su predecesor inmediato. Para cero o un elemento devuelve cero.",
     """fun contarCambios(xs: List<Int>): Int {
    var total = 0
    for (i in 1 until xs.size) {
        if (xs[i] != xs[i - 1]) total++
    }
    return total
}""", [([],0), ([3],0), ([1,1,2,2,1],2), ([-1,0,-1,0],3)]),
    ("kotlin", "rachaAscendente", "Implementa fun rachaAscendente(xs: List<Int>): Int. Devuelve la longitud de la subsecuencia contigua estrictamente ascendente más larga. Para una lista vacía devuelve cero.",
     """fun rachaAscendente(xs: List<Int>): Int {
    if (xs.isEmpty()) return 0
    var best = 1
    var current = 1
    for (i in 1 until xs.size) {
        current = if (xs[i] > xs[i - 1]) current + 1 else 1
        best = maxOf(best, current)
    }
    return best
}""", [([],0), ([6],1), ([2,2,2],1), ([1,4,3,5,7,2],3)]),
)
