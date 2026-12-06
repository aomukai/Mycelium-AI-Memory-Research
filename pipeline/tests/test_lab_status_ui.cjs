const fs=require('fs'),vm=require('vm'),assert=require('assert');
const src=fs.readFileSync(process.argv[2],'utf8');
const funcs=src.slice(src.indexOf('function renderLabStatus('),src.indexOf('\nfunction countdown',src.indexOf('function renderLabStatus(')));
const nodes={};let fail=true, renders=0;
const context={state:{session:{username:'test'}},document:{documentElement:{dataset:{}},querySelector:()=>({setAttribute(){}})},$:id=>nodes[id]??={},AbortSignal,Date,api:async()=>{if(fail)throw Error('network');return {server_time:Date.now()/1000,lab_status:{state:'running',summary:'Normal'}}},renderDashboard:()=>{renders++;nodes['#pipelineControlButton'].disabled=false;}};
vm.createContext(context);vm.runInContext(funcs,context);
(async()=>{
 await vm.runInContext('loadDashboard().catch(()=>{})',context);
 assert.equal(context.document.documentElement.dataset.labState,'stopped');assert.equal(nodes['#pipelineControlButton'].disabled,true);assert.match(nodes['#labStatusSummary'].textContent,/unknown/);
 fail=false;await vm.runInContext('loadDashboard()',context);
 assert.equal(context.document.documentElement.dataset.labState,'running');assert.equal(context.state.connectionLost,false);assert.equal(nodes['#pipelineControlButton'].disabled,false);assert.equal(renders,1);
 vm.runInContext("renderLabStatus({state:'paused',summary:'Repairing'})",context);assert.equal(context.document.documentElement.dataset.labState,'paused');assert.equal(nodes['#labStatusAction'].textContent,'');
 console.log('PASS: disconnect, honest unknown state, automatic reconnect, controls restored, pause theme');
})().catch(e=>{console.error(e);process.exitCode=1;});
