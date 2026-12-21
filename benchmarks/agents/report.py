"""Write a standalone, filterable Russian comparison to stdout."""

from html import escape
import json

from .score import ARMS, HERE, load_records, score

NAMES = ["Без навыков", "Текст", "Графы", "С памяткой", "С проверкой", "Без навыков"]


def label(value):
    return escape(str(value)) if value is not None else "—"


def view(single):
    source = HERE / ("single.jsonl" if single else "primary.jsonl")
    stats = score(source, single)["arms"]
    key = json.loads((HERE / "key.json").read_text())
    tasks = json.loads((HERE / "tasks.json").read_text())
    rows = {
        (arm, row["id"]): row
        for (arm, _), group in load_records(source).items()
        for row in group["rows"]
    }
    headers = ""
    for arm, name in zip(ARMS, NAMES):
        result = stats[arm]
        n = result["correct"]
        headers += f"""<th>{arm} · {"7B" if arm == "S" else "1.5B"}<br>{name}
        <strong>{n}/30</strong><meter min="0" max="30" value="{n}"></meter>
        <small>{result["calls"]} запросов<br>{result["input_tokens"]:,} вх. токенов</small></th>"""
    body = []
    for i, task in enumerate(tasks, 1):
        uid = task["id"]
        ref = key[uid]
        answer = ref["answer"]
        route = ref["route"]
        e = rows["E", uid]
        s = rows["S", uid]
        differs = (e["answer"] == answer) != (s["answer"] == answer)
        data = escape(json.dumps(task["data"], indent=2, ensure_ascii=False))
        cells = f"""<td><b>{i:02} · {label(route)}</b><details><summary>{label(task["question"])}</summary>
        <pre>{data}</pre></details>Эталон <code>{label(answer)}</code></td>"""
        for arm in ARMS:
            row = rows[arm, uid]
            ok = row["answer"] == answer
            detail = ""
            if arm in "CDE":
                obs = row["observation"] or {}
                actual = obs.get("facts", {}).get("result", obs.get("status"))
                trace = " → ".join(op for op, _ in obs.get("trace", []))
                detail = f"""<details><summary>Маршрут</summary>{label(row["route"])}
                <small>Граф</small>{label(actual)}<small>Шаги</small>{label(trace or None)}
                <small>Черновик</small>{label(row["draft"])}</details>"""
                if row["feedback"]:
                    detail += f"<details><summary>Сигнал</summary>{label(row['feedback'])}</details>"
            cells += f"""<td class="{"ok" if ok else "miss"}"><code>{"✓" if ok else "×"} {label(row["answer"])}</code>{detail}</td>"""
        body.append(
            f'<tr data-route="{escape(route)}" data-diff="{int(differs)}">{cells}</tr>'
        )
    return f"""<section id="{"single" if single else "batch"}" {"hidden" if single else ""}>
    <table><thead><tr><th>Задача и ключ<small>Откройте вопрос для просмотра данных</small></th>
    {headers}</tr></thead><tbody>{"".join(body)}</tbody></table></section>"""


def render():
    return (
        """<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SkillGraph · 30 задач</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;padding:24px;max-width:1550px;font:15px/1.5 system-ui;color:#172944;background:#f8fafc}
h1{font-size:clamp(25px,4vw,40px);margin:8px 0;letter-spacing:-.04em}p{max-width:900px}nav{display:flex;gap:14px;align-items:center;flex-wrap:wrap;margin:20px 0}
select{font:inherit;background:white;border:1px solid #aebaca;border-radius:6px;padding:8px}section{overflow:auto;max-height:72vh;border:1px solid #ced8e2;border-radius:10px}
table{width:100%;border-spacing:0;table-layout:fixed;min-width:1180px}th,td{text-align:left;vertical-align:top;padding:12px;border-bottom:1px solid #dfe6ee;overflow-wrap:anywhere}
th{position:sticky;top:0;background:#142b4b;color:white;z-index:1}th:first-child{width:29%}td:first-child{background:white}
strong{display:block;font-size:23px;margin-top:8px}meter{width:100%;accent-color:#21ae91}small{display:block;opacity:.82;font-weight:400;margin:6px 0}
b{color:#295489;font-size:13px}code{font-weight:bold;font-size:13px}details{font-size:13px;margin:6px 0}summary{cursor:pointer}summary:hover{text-decoration:underline}
pre{white-space:pre-wrap;background:#f1f5fa;padding:10px}td.ok{background:#e5f7ef;color:#07563d}td.miss{background:#fff5ee;color:#87331d}
</style><main><b>SKILLGRAPH &nbsp; / &nbsp; 30 ЗАДАЧ &nbsp; / &nbsp; 6 ВАРИАНТОВ</b>
<h1>Где теряется правильный ответ?</h1>
<p>Сравните ответ модели с эталоном. В столбцах C, D и E можно открыть маршрут и проверить, что вернул граф. Прочерк в ответе означает, что он не прошёл разбор. Вариант E получает один шанс на исправление.</p>
<nav><select id="mode" aria-label="Режим">
<option value="batch">Основной · по пять задач</option><option value="single">Диагностика · по одной</option></select>
<select id="route" aria-label="Навык"><option value="">Все задачи</option>
<option>ast-scanner</option><option>operator-critic</option><option>silent-unwired</option>
<option>hypothesis-driven-closed-loop</option><option value="none">Вне области графов</option></select>
<label><input id="diff" type="checkbox"> Только где выиграл E или S</label><output id="count"></output></nav>
<p>Итоги в заголовке всегда по всем 30 задачам. Фильтры меняют только список строк.</p>"""
        + view(False)
        + view(True)
        + """
<p>В обоих режимах использованы одни и те же задачи с новыми ответами. Повторный запуск проверяет влияние формата. Он не расширяет выборку.</p></main>
<script>
const byId=id=>document.getElementById(id);
function update(){
  let count=0;
  for(const section of document.querySelectorAll("section")){
    section.hidden=section.id!==byId("mode").value;
    if(section.hidden)continue;
    for(const row of section.querySelectorAll("tbody tr")){
      const route=byId("route").value;
      row.hidden=!!((route && row.dataset.route!==route)||(byId("diff").checked && row.dataset.diff!=="1"));
      if(!row.hidden)count++;
    }
  }
  byId("count").textContent="Показано "+count+" из 30";
}
document.querySelector("nav").addEventListener("change",update); update();
</script></html>"""
    )


if __name__ == "__main__":
    print(render())
