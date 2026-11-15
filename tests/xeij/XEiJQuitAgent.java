/* SPDX-License-Identifier: GPL-2.0 */
/* Graceful shutdown of one owned XEiJ JVM. No signals, name matching or kill. */
import com.sun.tools.attach.VirtualMachine;
import java.lang.instrument.Instrumentation;
import java.nio.file.Path;
import java.util.Properties;
import java.util.concurrent.TimeUnit;
import javax.swing.SwingUtilities;
public class XEiJQuitAgent {
 static void validate(Properties props,String expected)throws Exception {
  Path wanted=Path.of(expected).toRealPath();
  Path actual=Path.of(props.getProperty("java.io.tmpdir", "")).toRealPath();
  if(!wanted.equals(actual) || !props.getProperty("sun.java.command", "").contains("XEiJ.jar"))
   throw new IllegalArgumentException("Refusing shutdown: JVM does not match the owned XEiJ run directory");
 }
 public static void agentmain(String expected,Instrumentation instrumentation)throws Exception {
  validate(System.getProperties(),expected);
  Class<?> xeij=Class.forName("xeij.XEiJ");
  xeij.getField("prgTiniLog").setBoolean(null,true);
  SwingUtilities.invokeLater(()->{try {
   xeij.getMethod("prgTini").invoke(null);
  }catch(Exception e){throw new RuntimeException(e);}});
 }
 public static void main(String[] args)throws Exception {
  if(args.length!=3 && !(args.length==4 && args[3].equals("--request-only")))
   throw new IllegalArgumentException("Usage: XEiJQuitAgent PID OWN_RUN_DIRECTORY AGENT_JAR [--request-only]");
  long pid=Long.parseLong(args[0]);
  ProcessHandle process=ProcessHandle.of(pid).orElseThrow();
  VirtualMachine vm=VirtualMachine.attach(args[0]);
  try {validate(vm.getSystemProperties(),args[1]);vm.loadAgent(Path.of(args[2]).toRealPath().toString(),Path.of(args[1]).toRealPath().toString());}
  finally {try{vm.detach();}catch(Exception e){if(process.isAlive())throw e;}}
  // A caller that owns this JVM as a child must reap it itself. Waiting
  // here would wait for a zombie that the blocked parent cannot reap.
  if(args.length==4) {
   System.out.println("Owned XEiJ shutdown requested; caller must wait for its child: PID "+pid);
   return;
  }
  process.onExit().get(15,TimeUnit.SECONDS);
  System.out.println("Owned XEiJ exited through prgTini: PID "+pid);
 }
}
