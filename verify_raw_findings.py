"""Reproduce two manually reviewed findings from the downloaded raw dataset."""
from collections import Counter
import json
from pathlib import Path
import re

from querypatch import execute_readonly

ROOT = Path(__file__).resolve().parent


def source_line(number):
    path=ROOT/'data/raw/querypatch_sqlite_edge_cases.jsonl'
    return json.loads(path.read_text(encoding='utf-8').splitlines()[number-1])


def main():
    row=source_line(1)
    answer=json.loads(row['enhanced_completion'])
    schema=re.search(r'Schema:\s*(.*?)\s*Task:',row['enhanced_prompt'],re.S).group(1)
    fixture=("INSERT INTO categories VALUES(1,'Shared'),(2,'Shared'),(3,'Empty');"
             "INSERT INTO items VALUES(10,1,5),(11,1,7),(12,2,3);")
    columns, actual=execute_readonly(schema,fixture,answer['corrected_sql'])
    expected=[('Shared',12),('Shared',3),('Empty',0)]
    assert Counter(actual)!=Counter(expected)
    finding1={'dataset':'querypatch_sqlite_edge_cases.jsonl','source_line':1,
              'finding':'The proposed repair merges different categories with the same name.',
              'fixture_sql':fixture,'expected_rows':expected,'actual_rows':actual,
              'interpretation':'The task asks for each category; category ids distinguish entities. The generated repair retains GROUP BY category_name.'}
    row=source_line(907); answer=json.loads(row['enhanced_completion'])
    schema=re.search(r'Schema:\s*(.*?)\s*Task:',row['enhanced_prompt'],re.S).group(1)
    candidate=row['enhanced_prompt'].split('Candidate SQL:',1)[1].strip()
    fixture=("INSERT INTO clubs VALUES(1,'Books');"
             "INSERT INTO members VALUES(1,1,'2023-02-01'),(2,1,'2023-02-01');")
    before=execute_readonly(schema,fixture,candidate)
    after=execute_readonly(schema,fixture,answer['corrected_sql'])
    assert before==after==(2,[(1,2)])
    finding2={'dataset':'querypatch_sqlite_edge_cases.jsonl','source_line':907,
              'finding':'The explanation incorrectly says SQLite requires an alias on every derived table.',
              'candidate_executes':True,'candidate_and_repair_rows':before[1],
              'fixture_sql':fixture,'explanation':answer['explanation'],
              'interpretation':'Both versions execute and return the same rows; the claimed missing-alias syntax error is absent.'}
    path=ROOT/'reports/reproduced_findings.json'
    path.write_text(json.dumps([finding1,finding2],indent=2),encoding='utf-8')
    print('PASS: reproduced a semantic repair failure and an incorrect SQLite syntax explanation. '+str(path))


if __name__=='__main__': main()
