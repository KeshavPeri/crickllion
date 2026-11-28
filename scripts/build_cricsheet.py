#!/usr/bin/env python3
"""Create deterministic, evidence-backed Cricsheet puzzles using only Python stdlib."""
import argparse, csv, hashlib, json, zipfile
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
LICENSE="https://cricsheet.org/licensing/"
DOWNLOADS="https://cricsheet.org/downloads/"
WINDOW=2025
NON_BOWLER={"run out","retired hurt","obstructing the field","retired out","hit the ball twice","handled the ball"}
TIERS=(1,2,4,6)

def ident(category,prompt): return "cs-"+hashlib.sha1((category+"|"+prompt).encode()).hexdigest()[:12]

def parse(paths):
    matches=[]; names=defaultdict(set); appearances=defaultdict(int)
    for path in sorted(paths):
        archive=path.stem.replace("_json","")
        source=DOWNLOADS
        with zipfile.ZipFile(path) as z:
            for filename in sorted(n for n in z.namelist() if n.endswith(".json")):
                d=json.loads(z.read(filename)); info=d.get("info",{}); date=str((info.get("dates") or [""])[0])
                year=int(date[:4]) if date[:4].isdigit() else 0
                if not year or year>WINDOW: continue
                reg=info.get("registry",{}).get("people",{})
                def pid(n):
                    names[reg.get(n,n)].add(n)
                    return reg.get(n,n)
                gender=info.get("gender","male")
                match_type=info.get("match_type","").lower()
                comp=info.get("competition",{}) or info.get("event",{})
                compname=comp.get("name","") if isinstance(comp,dict) else ""
                if "indian premier league" in compname.lower() or archive=="ipl": fmt="IPL"
                elif "women's premier league" in compname.lower() or archive=="wpl": fmt="WPL"
                elif match_type=="test": fmt="Test"
                elif match_type=="odi": fmt="ODI"
                elif match_type in ("t20","it20") and info.get("team_type")=="international": fmt="T20I"
                else: fmt=match_type.upper() or archive.upper()
                roster=defaultdict(set)
                for team,players in info.get("players",{}).items():
                    for n in players:
                        p=pid(n); roster[team].add(p); appearances[p]+=1
                innings=[]
                for inn in d.get("innings",[]):
                    if inn.get("super_over"): continue
                    team=inn.get("team",""); bat=defaultdict(int); bowl=defaultdict(int)
                    for over in inn.get("overs",[]):
                        for ball in over.get("deliveries",[]):
                            batter=pid(ball["batter"]); bowler=pid(ball["bowler"])
                            bat[batter]+=ball.get("runs",{}).get("batter",0)
                            for wicket in ball.get("wickets",[]):
                                if wicket.get("kind","").lower() not in NON_BOWLER: bowl[bowler]+=1
                    innings.append({"team":team,"bat":dict(bat),"bowl":dict(bowl)})
                matches.append({"year":year,"season":str(info.get("season",year)),"gender":gender,"fmt":fmt,
                    "venue":info.get("venue",""),"teams":info.get("teams",[]),
                    "roster":dict(roster),"innings":innings,"source":source})
    return matches,names,appearances

def record(category,prompt,rows,display,appearances,source,stat_unit):
    answers=[]
    ranked_appearances=sorted((appearances.get(p,0),p) for p,_ in rows)
    counts=[n for n,_ in ranked_appearances]
    q1,q2,q3=(counts[int(q*(len(counts)-1))] for q in (.25,.50,.75))
    def question_reward(p):
        count=appearances.get(p,0)
        return 6 if count<=q1 else 4 if count<=q2 else 2 if count<=q3 else 1
    for p,stat in rows:
        reward=question_reward(p);count=appearances.get(p,0)
        answers.append({"player_id":p,"name":display[p],"runs":reward,
          "aliases":[],"evidence":f"{stat} {stat_unit}".strip(),
          "tier_basis":f"{count} scorecard-listed appearances in the supplied archives through {WINDOW}; inverse quartile within this puzzle"})
    family=("career milestones" if "career" in category.lower() else "franchise" if "franchise" in category.lower() else "bowling" if "bowling" in category.lower() else "grounds" if "ground" in category.lower() else "head-to-head" if "head-to-head" in category.lower() else "batting")
    return {"id":ident(category,prompt),"category":category,"prompt":prompt,"answers":answers,
      "family":family,"source":{"label":"Cricsheet match scorecards (ODC-BY)","url":DOWNLOADS,"license":LICENSE}}

def ranked(rows,n=10,min_answers=6,max_answers=15):
    rows=sorted(rows,key=lambda x:(-x[1],x[0]))
    if len(rows)<min_answers:return []
    threshold=rows[min(n,len(rows))-1][1]
    chosen=[x for x in rows if x[1]>=threshold]
    return chosen if len(chosen)<=max_answers else []

def spread(rows,n):
    """Pick stable samples across sorted seasons/teams, retaining genre breadth."""
    rows=sorted(rows,key=lambda r:(r["prompt"],r["id"]))
    if len(rows)<=n:return rows
    return [rows[round(i*(len(rows)-1)/(n-1))] for i in range(n)] if n>1 else rows[:1]

def build(matches,names,appearances):
    display={p:min(ns,key=lambda n:(len(n),n)) for p,ns in names.items()}
    batting=defaultdict(lambda:defaultdict(int)); bowling=defaultdict(lambda:defaultdict(int))
    franchise=defaultdict(lambda:defaultdict(int)); h2h=defaultdict(dict); grounds=defaultdict(dict)
    for m in matches:
        ipl=m["fmt"]=="IPL"; wpl=m["fmt"]=="WPL"
        for team,members in m["roster"].items():
            if ipl:
                for p in members: franchise[team][p]+=1
        for inn in m["innings"]:
            team=inn["team"]; opponent=next((t for t in m["teams"] if t!=team),"opposition")
            bat_key=(m["fmt"],m["gender"],m["season"] if (ipl or wpl) else str(m["year"]),team,m["source"])
            bowlteam=opponent
            bowl_key=(m["fmt"],m["gender"],m["season"] if (ipl or wpl) else str(m["year"]),bowlteam,m["source"])
            for p,runs in inn["bat"].items():
                batting[bat_key][p]+=runs
                if runs>=100:
                    h2h[(m["fmt"],m["gender"],team,opponent,m["source"])][p]=max(h2h[(m["fmt"],m["gender"],team,opponent,m["source"])].get(p,0),runs)
                    if m["venue"]: grounds[(m["fmt"],m["gender"],m["venue"],m["source"])][p]=max(grounds[(m["fmt"],m["gender"],m["venue"],m["source"])].get(p,0),runs)
            for p,wickets in inn["bowl"].items(): bowling[bowl_key][p]+=wickets
    records=[]
    def push(category,prompt,rows,source,unit,n=10):
        rows=ranked(rows,n)
        if len(rows)>=6: records.append(record(category,prompt,rows,display,appearances,source,unit))
    for (fmt,gender,period,team,source),totals in sorted(batting.items()):
        rows=sorted(totals.items(),key=lambda x:(-x[1],x[0]))
        scope=("women's " if gender=="female" else "men's ") if fmt in ("ODI","T20I","Test") else ""
        prompt=f"Which batters were among the ten highest run scorers for {team} in the {period} {scope}{fmt} scorecards?"
        if fmt in ("IPL","WPL"):
            category=f"{fmt} season batting leaders"
        elif gender=="female": category="Women's international batting leaders"
        else: category="International batting leaders"
        push(category,prompt,rows,source,"runs")
    for (fmt,gender,period,team,source),totals in sorted(bowling.items()):
        if fmt not in ("IPL","WPL","ODI","T20I","Test"):continue
        scope=("women's " if gender=="female" else "men's ") if fmt in ("ODI","T20I","Test") else ""
        prompt=f"Which bowlers were among the ten highest wicket takers for {team} in the {period} {scope}{fmt} scorecards?"
        category=f"{fmt} season bowling leaders" if fmt in ("IPL","WPL") else ("Women's international bowling leaders" if gender=="female" else "International bowling leaders")
        push(category,prompt,sorted(totals.items(),key=lambda x:(-x[1],x[0])),source,"credited wickets")
    # Untruncated crossover sets: prompts use a literal threshold and all qualifying IDs.
    teams=sorted(franchise)
    for i,a in enumerate(teams):
        for b in teams[i+1:]:
            common=[p for p in set(franchise[a])&set(franchise[b]) if franchise[a][p]>=1 and franchise[b][p]>=1]
            if 6<=len(common)<=15:
                rows=[(p,f"{franchise[a][p]} for {a}; {franchise[b][p]} for {b}") for p in sorted(common)]
                src=next((m["source"] for m in matches if m["fmt"]=="IPL"),LICENSE)
                prompt=f"Which players were scorecard-listed for both {a} and {b} in at least one available IPL season through {WINDOW}?"
                records.append(record("IPL franchise crossovers",prompt,rows,display,appearances,src,"team appearances"))
    # Milestone answer lists explicitly select the top 15 innings, ties included.
    for groups,kind in ((h2h,"head"),(grounds,"ground")):
        for key,vals in sorted(groups.items()):
            # Key layouts differ intentionally for readable factual prompts.
            if kind=="head": fmt,gender,team,opp,source=key; label=f"for {team} against {opp}"
            else: fmt,gender,venue,source=key; label=f"at {venue}"
            rows=sorted(vals.items(),key=lambda x:(-x[1],x[0]))
            if len(rows)<6: continue
            threshold=rows[min(15,len(rows))-1][1]; rows=[x for x in rows if x[1]>=threshold]
            if len(rows)>15:continue
            scope=("women's " if gender=="female" else "men's ") if fmt in ("ODI","T20I","Test") else ""
            if kind=="head": prompt=f"Which batters recorded one of the 15 highest centuries {label} in available {scope}{fmt} scorecards through {WINDOW}?"; cat="Head-to-head century milestones"
            else: prompt=f"Which batters recorded one of the 15 highest centuries {label} in available {scope}{fmt} scorecards through {WINDOW}?"; cat="Ground century milestones"
            records.append(record(cat,prompt,rows,display,appearances,source,"runs"))
    # Multi-year ODI career windows. These are intentionally scoped to supplied
    # scorecards, rather than presented as all-time career records.
    career_bat=defaultdict(int); career_bowl=defaultdict(int)
    team_bat=defaultdict(lambda:defaultdict(int)); team_bowl=defaultdict(lambda:defaultdict(int))
    for m in matches:
        if m["fmt"]!="ODI" or not 2011<=m["year"]<=WINDOW: continue
        gender=m["gender"]
        for inn in m["innings"]:
            team=inn["team"]; opp=next((t for t in m["teams"] if t!=team),"opposition")
            for p,runs in inn["bat"].items():
                career_bat[(gender,p)]+=runs; team_bat[(gender,team)][p]+=runs
            for p,wickets in inn["bowl"].items():
                career_bowl[(gender,p)]+=wickets; team_bowl[(gender,opp)][p]+=wickets
    source=DOWNLOADS
    career_rows=[]
    male_wickets=sorted(((p,n) for (g,p),n in career_bowl.items() if g=="male" and n>100),key=lambda x:(-x[1],x[0]))
    if len(male_wickets)>=6:
        prompt=f"Which players took more than 100 credited wickets in Cricsheet's published men's ODI scorecards dated 2011 through {WINDOW}?"
        career_rows.append(record("Career milestones",prompt,male_wickets,display,appearances,source,"credited ODI wickets (2011–2025)"))
    global_specs=[
        (career_bat,"male",2500,"runs","men's ODI batters","scored at least 2,500 runs"),
        (career_bat,"female",1000,"runs","women's ODI batters","scored at least 1,000 runs"),
        (career_bowl,"male",50,"credited wickets","men's ODI bowlers","took at least 50 credited wickets"),
        (career_bowl,"female",25,"credited wickets","women's ODI bowlers","took at least 25 credited wickets"),
    ]
    for totals,gender,threshold,unit,label,criterion in global_specs:
        vals=sorted(((p,n) for (g,p),n in totals.items() if g==gender and n>=threshold),key=lambda x:(-x[1],x[0]))
        if len(vals)>=6:
            prompt=f"Which {label} {criterion} in Cricsheet's published scorecards dated 2011 through {WINDOW}?"
            career_rows.append(record("Career milestones",prompt,vals,display,appearances,source,f"{unit} (2011–2025)"))
    team_candidates=[]
    team_specs=(("male","runs",(1500,2500,3500)),("male","wickets",(50,100,150)),
                ("female","runs",(500,1000,1500)),("female","wickets",(25,50,75)))
    for gender,metric,thresholds in team_specs:
        totals_by_team=team_bat if metric=="runs" else team_bowl
        for (g,team),scores in sorted(totals_by_team.items()):
            if g!=gender: continue
            for threshold in thresholds:
                vals=sorted(((p,n) for p,n in scores.items() if n>=threshold),key=lambda x:(-x[1],x[0]))
                if len(vals)<6: continue
                scope="men's " if gender=="male" else "women's "
                if metric=="runs": question=f"Which batters for {team} scored at least {threshold} runs in {scope}ODI scorecards dated 2011 through {WINDOW}?"; unit="runs"
                else: question=f"Which bowlers for {team} took at least {threshold} credited wickets in {scope}ODI scorecards dated 2011 through {WINDOW}?"; unit="credited wickets"
                team_candidates.append(record("Career milestones",question,vals,display,appearances,source,f"{unit} (2011–2025)"))
    career_rows.extend(spread(team_candidates,12))
    records.extend(career_rows)
    # Folded source-specific duplicate prompts are removed deterministically.
    unique={r["id"]:r for r in records}
    groups=defaultdict(list)
    for r in unique.values(): groups[r["category"]].append(r)
    quotas={"IPL franchise crossovers":35,"IPL season batting leaders":35,"IPL season bowling leaders":20,
      "International batting leaders":40,"International bowling leaders":25,
      "Women's international batting leaders":15,"Women's international bowling leaders":10,
      "WPL season batting leaders":10,"WPL season bowling leaders":5,
      "Head-to-head century milestones":8,"Ground century milestones":7,"Career milestones":13}
    chosen=[]; used=set()
    for category,quota in quotas.items():
        available=groups.get(category,[])
        if category=="Career milestones":
            core=[r for r in available if "more than 100 credited wickets" in r["prompt"]]
            rest=[r for r in available if r not in core]
            picked=core[:1]+spread(rest,max(0,quota-len(core[:1])))
        else: picked=spread(available,quota)
        chosen.extend(picked); used.update(r["id"] for r in picked)
    # Fill short categories from the remaining broad archive categories, evenly.
    target=sum(quotas.values())
    if len(chosen)<target:
        remaining=sorted((r for r in unique.values() if r["id"] not in used),key=lambda r:(r["category"],r["prompt"],r["id"]))
        chosen.extend(remaining[:target-len(chosen)])
    return sorted(chosen[:target],key=lambda r:r["id"])

def add_aliases(records,names,csv_paths):
    aliases=defaultdict(set); canonical={}
    for csv_path in csv_paths:
        if csv_path and csv_path.exists():
            with csv_path.open(encoding="utf-8-sig",newline="") as f:
                for row in csv.DictReader(f):
                    if not row.get("identifier"): continue
                    for field in ("name","unique_name"):
                        if row.get(field): aliases[row["identifier"]].add(row[field])
    for p,values in aliases.items():
        expanded=[n for n in values if any(c.islower() for c in n.split()[0]) and len(n.split()[0])>1]
        if expanded: canonical[p]=min(expanded,key=lambda n:(-len(n.split()),-len(n),n))
    for r in records:
        for a in r["answers"]:
            p=a["player_id"]
            all_names=aliases.get(p,set())|names.get(p,set())
            if p in canonical:
                a["name"]=canonical[p]
            a["aliases"]=sorted(all_names-{a["name"]})

def validate(rs):
    ids=set()
    for r in rs:
        assert r["id"] not in ids;ids.add(r["id"])
        assert len(r["answers"])>=6 and (r["family"]=="career milestones" or len(r["answers"])<=15),(r["prompt"],len(r["answers"]))
        assert all(a["runs"] in TIERS and a["player_id"] and a["evidence"] and a["tier_basis"] for a in r["answers"])

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("archives",nargs="*",type=Path)
    ap.add_argument("--people-csv",type=Path,default=Path.home()/"Downloads"/"people.csv")
    ap.add_argument("--names-csv",type=Path,default=Path.home()/"Downloads"/"names.csv")
    ap.add_argument("--output",type=Path,default=ROOT/"content/generated.json")
    a=ap.parse_args()
    paths=a.archives or [Path.home()/"Downloads"/f for f in ("ipl_json.zip","wpl_json.zip","odis_male_json.zip","odis_female_json.zip","t20s_json.zip","tests_male_json.zip")]
    missing=[str(p) for p in paths if not p.exists()]
    if missing:ap.error("missing ZIPs: "+", ".join(missing))
    ms,names,apps=parse(paths); rs=build(ms,names,apps);add_aliases(rs,names,[a.people_csv,a.names_csv]);validate(rs)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(rs,ensure_ascii=False,indent=2)+"\n")
    from collections import Counter
    print(f"Wrote {len(rs)} prompts: "+", ".join(f"{k}={v}" for k,v in sorted(Counter(r['category'] for r in rs).items())))

if __name__=="__main__":main()
