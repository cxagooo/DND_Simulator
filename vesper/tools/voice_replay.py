#!/usr/bin/env python3
"""Replay a whole exchange through Vesper's DM queue in an isolated temporary table."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile

from voice_lab import LAB, SCHEMA, base, call, dumps, read
from tools.replay.bridge import dispatch
from server.store import DEFAULT
from tools.replay.table import Table
from server.world import load_module


def episode(key, folder, live=False):
    script=read(LAB/"street.json")
    with tempfile.TemporaryDirectory(prefix="vesper-table-") as td:
        table=Table(Path(td)/"table.sqlite")
        # Preserve the action catalogue used for the published voice comparison.
        world=load_module(DEFAULT)
        for child in ("rose","thorn"):
            world["things"][child]["commands"].pop("force_inside",None)
        table.create(world)
        token=table.invite()
        table.join(token)
        def submit(n,text):
            return table.declare(token,f"speech-{n}",text)["receipt"]["request"]
        for n,(text,reply) in enumerate(script["seed"]):
            table.direct(reply=dict(id=submit(n,text),text=reply))
        replies=[]
        for index,text in enumerate(script["turns"],1):
            calls=[]
            def provider(data):
                # The recorded trials predate free-text character pages. Keep
                # the original input format so fingerprints stay verifiable.
                data["player"].get("me",{}).pop("notes",None)
                # Give the model identical dummy ids across trials. The queue retains its real ids.
                data["request"]["id"]=f"street{index:08}"
                suffix="-result" if calls else ""
                response=call(folder/f"street-{key}{index}{suffix}.json",base(key)+"\n"+dumps(data),SCHEMA,live)
                calls.append(response)
                return response
            dispatch(table,submit(index+100,text),provider)
            # play replies are discarded by the real bridge. Keep the actual displayed narration.
            replies.append(calls[-1]["reply"].strip())
            if table.view(token)["waiting"] or table.dialogue(token)[-1]["text"]!=replies[-1]:
                raise ValueError("Reply did not reach its audience")
        return replies


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=LAB/"results")
    p.add_argument("--live",action="store_true",help="use Codex credits to fill missing responses")
    p.add_argument("--versions",default="ABCDEF")
    args=p.parse_args()
    if not set(args.versions)<=set("ABCDEF"):
        p.error("Choose A through F")
    with ThreadPoolExecutor(max_workers=2) as pool:
        for k,lines in zip(args.versions,pool.map(lambda k:episode(k,args.out,args.live),args.versions)):
            print(k,*lines,sep="\n")
