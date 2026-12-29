-- Consultas analíticas de exemplo sobre fato_clima_horario.
-- Rode com: psql -h localhost -U clima -d clima -f sql/consultas_analiticas.sql

-- 1) Resumo diário: temperatura média/mínima/máxima e chuva acumulada
SELECT
    data,
    ROUND(AVG(temperatura_c)::numeric, 1)  AS temp_media_c,
    ROUND(MIN(temperatura_c)::numeric, 1)  AS temp_min_c,
    ROUND(MAX(temperatura_c)::numeric, 1)  AS temp_max_c,
    ROUND(SUM(precipitacao_mm)::numeric, 1) AS chuva_total_mm
FROM fato_clima_horario
GROUP BY data
ORDER BY data DESC;

-- 2) Hora mais quente de cada dia
SELECT DISTINCT ON (data)
    data,
    hora,
    temperatura_c
FROM fato_clima_horario
ORDER BY data DESC, temperatura_c DESC;

-- 3) Temperatura média por hora do dia (padrão diurno)
SELECT
    hora,
    ROUND(AVG(temperatura_c)::numeric, 1) AS temp_media_c,
    ROUND(AVG(umidade_pct)::numeric, 0)   AS umidade_media_pct
FROM fato_clima_horario
GROUP BY hora
ORDER BY hora;

-- 4) Horas de chuva forte (acima de 5 mm/h) e vento máximo do período
SELECT
    COUNT(*) FILTER (WHERE precipitacao_mm > 5) AS horas_chuva_forte,
    ROUND(MAX(vento_kmh)::numeric, 1)           AS vento_max_kmh,
    ROUND(AVG(umidade_pct)::numeric, 0)         AS umidade_media_pct
FROM fato_clima_horario;

-- 5) Variação de temperatura hora a hora (função de janela)
SELECT
    medido_em,
    temperatura_c,
    ROUND((temperatura_c - LAG(temperatura_c) OVER (ORDER BY medido_em))::numeric, 1)
        AS variacao_c
FROM fato_clima_horario
ORDER BY medido_em DESC
LIMIT 24;
