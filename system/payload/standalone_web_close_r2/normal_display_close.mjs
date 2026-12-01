// Owned stdin lifecycle only. All HTTP/evidence cleanup remains with runtime.close.
export function installNormalDisplayStop(runtime,{input=process.stdin,signals=process,
 stderr=process.stderr,setExitCode=code=>{process.exitCode=code;}}={}){
 if(typeof runtime?.close!=='function')throw Error('DISPLAY_NORMAL_CLOSE_REQUIRED');
 let closing, buffered='';
 const report=error=>{stderr.write(String(error)+'\n');setExitCode(1);};
 const stop=()=>closing??=(async()=>{
  input.pause();
  try{await runtime.close();}
  finally{
   input.removeListener('data',onData);
   input.removeListener('end',onSignal);
   signals.removeListener('SIGINT',onSignal);signals.removeListener('SIGTERM',onSignal);
   // Windows pause() leaves an owned stdin PIPE referenced while its supervisor
   // retains the writing end. Release it only after normal HTTP/evidence close.
   input.destroy();
  }
 })();
 const onData=text=>{
  // The supervisor writes lines; pipe chunks need not preserve line boundaries.
  const lines=(buffered+text).split('\n');buffered=lines.pop();
  if(lines.some(line=>line.trim()==='stop-read-only-display'))void stop().catch(report);
 };
 const onSignal=()=>{void stop().catch(report);};
 input.setEncoding('utf8');input.on('data',onData);input.once('end',onSignal);
 signals.once('SIGINT',onSignal);signals.once('SIGTERM',onSignal);
 return {stop};
}
