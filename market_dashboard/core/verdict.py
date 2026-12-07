"""Conclusión conjunta de las tres matrices -> 'clima' del mercado."""


def combine(info, f, m, mo):
    F, M, Mo = f.get("score"), m.get("score"), mo.get("score")
    parts = [x for x in (F, M, Mo) if x is not None]
    # Manía alta resta (riesgo), momentum y fundamentales suman
    health = None
    if F is not None and Mo is not None and M is not None:
        health = 0.40 * F + 0.35 * Mo + 0.25 * (100 - M)
    elif parts:
        health = sum(parts) / len(parts)
    F, M, Mo = F or 50, M or 50, Mo or 50
    if Mo >= 60 and M >= 65 and F < 50:
        regime, icon, sky = "Fase tardía con euforia", "storm", "storm"
        txt = "La tendencia es alcista y el sentimiento está eufórico, pero los fundamentales no lo respaldan. Es el patrón clásico de burbuja: precio y narrativa por delante del negocio. Reducir exposición y exigir confirmación."
    elif Mo >= 60 and M >= 65:
        regime, icon, sky = "Alcista sobrecalentado", "hot", "hot"
        txt = "Tendencia fuerte y fundamentales sólidos, pero el sentimiento ya está estirado. El mercado puede seguir subiendo, aunque con riesgo creciente de correcciones bruscas; conviene escalonar entradas y proteger ganancias."
    elif Mo >= 58 and F >= 55:
        regime, icon, sky = "Alcista saludable", "sun", "sun"
        txt = "Precio, posicionamiento y fundamentales apuntan en la misma dirección sin euforia excesiva. Es el entorno más favorable: tendencia respaldada por el negocio y sin saturación de sentimiento."
    elif Mo >= 58:
        regime, icon, sky = "Alcista con respaldo débil", "partly", "partly"
        txt = "El precio sube, pero los fundamentales son mediocres. La tendencia puede continuar por flujo y momentum, pero es frágil si el sentimiento cambia."
    elif Mo < 42 and M < 40 and F >= 55:
        regime, icon, sky = "Miedo con buenos fundamentos", "rain_sun", "rain_sun"
        txt = "El precio cae y el sentimiento es pesimista, mientras los fundamentales siguen sólidos. Históricamente es donde se forman oportunidades de largo plazo, pero conviene esperar estabilización de precio (recuperar la MA66) antes de actuar."
    elif Mo < 42 and F < 50:
        regime, icon, sky = "Tendencia bajista con deterioro", "storm", "storm"
        txt = "Precio débil y fundamentales flojos: no hay un soporte de valor claro. Prevalece la prudencia; el miedo aún puede intensificarse."
    elif Mo < 42:
        regime, icon, sky = "Corrección en curso", "rain", "rain"
        txt = "El momentum es negativo pero el sentimiento aún no muestra capitulación total. Fase de corrección: espera señales de agotamiento (volumen alto, divergencias COT, recuperación de medias)."
    else:
        regime, icon, sky = "Transición / lateral", "cloud", "cloud"
        txt = "Señales mixtas entre tendencia, sentimiento y valoración. Mercado sin dirección clara; la selectividad importa más que la exposición general."
    # coherencia entre matrices
    flags = []
    if Mo >= 58 and M < 35: flags.append("Divergencia: sube el precio pero el sentimiento sigue temeroso (muro de preocupación, suele ser sano).")
    if Mo < 42 and M >= 65: flags.append("Divergencia peligrosa: el precio cae mientras el sentimiento sigue eufórico (la gente aún compra la caída).")
    if F >= 65 and Mo < 42: flags.append("Valor sin tendencia: negocio sólido con precio castigado; vigilar un cambio de momentum.")
    if F < 45 and Mo >= 58: flags.append("Tendencia sin sustento: el precio ignora fundamentales débiles.")
    return {"score": health, "regime": regime, "icon": icon, "sky": sky, "text": txt, "flags": flags,
            "scores": {"fundamentals": f.get("score"), "mania": m.get("score"), "momentum": mo.get("score")},
            "labels": {"fundamentals": f.get("label"), "mania": m.get("label"), "momentum": mo.get("label")}}
