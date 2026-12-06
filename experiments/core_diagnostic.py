"""Three predeclared interface diagnostics after the all-abstention dog trial.
Not a rerun or an improved score for that trial; no learned-memory evaluation.
"""
import json
from pathlib import Path
import sys
from mycelium.local_core import LocalCore

core=LocalCore(sys.argv[1])
cases=[
 ('plain_english',[{'role':'user','content':'Cocoa is a Cavalier King Charles Spaniel. What breed is Cocoa? Answer briefly.'}]),
 ('plain_japanese_name',[{'role':'user','content':'ココア is a Cavalier King Charles Spaniel. What breed is ココア? Answer briefly.'}]),
 ('simple_evidence',[{'role':'system','content':'Use the supplied evidence to answer the question. If the answer is absent, say unknown.'},
  {'role':'user','content':'Evidence: ココア is a Cavalier King Charles Spaniel.\nQuestion: What breed is ココア?'}])]
results=[]
for id,messages in cases:
 inputs=core.tokenizer.apply_chat_template(messages,add_generation_prompt=True,tokenize=True,return_dict=True,return_tensors='pt')
 with core.torch.inference_mode():
  output=core.model.generate(**inputs,max_new_tokens=48,do_sample=False,pad_token_id=core.tokenizer.eos_token_id)
 text=core.tokenizer.decode(output[0,inputs['input_ids'].shape[1]:],skip_special_tokens=True)
 results.append({'case':id,'messages':messages,'answer':text});print(id,text,flush=True)
Path('runs/002-dogs/core-diagnostic.json').write_text(json.dumps(results,indent=2,ensure_ascii=False))
