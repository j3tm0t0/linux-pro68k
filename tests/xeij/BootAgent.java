/* Test-only XEiJ debugger adapter. Guest hardware is not modified. */
import java.lang.instrument.Instrumentation;
import java.nio.file.*;
import java.util.*;
public class BootAgent {
 static Class<?> cpu,mem;
 static Object get(Class<?> c,String n)throws Exception{return c.getField(n).get(null);}
 static void set(String n,int v)throws Exception{cpu.getField(n).setInt(null,v);}
 static void action(String[] a)throws Exception {
  cpu=Class.forName("xeij.XEiJ"); mem=Class.forName("xeij.MainMemory");
  byte[] m=(byte[])get(mem,"mmrM8");
  if(a[0].equals("boot")){
   cpu.getMethod("mpuStop",String.class).invoke(null,(Object)null);
   byte[] b=Files.readAllBytes(Path.of(a[1])); int addr=Integer.decode(a[2]);
   System.arraycopy(b,0,m,addr,b.length);
   set("regSRS",0x2000);set("regSRI",0x700);set("regSRT1",0);set("regCCR",0);
   ((int[])get(cpu,"regRn"))[15]=0xf0000;set("regPC",addr);
   System.out.println("BOOT bytes="+b.length+" address="+a[2]+" emulated_ps="+get(cpu,"mpuClockTime")+" MHz="+get(cpu,"mpuClockMHz")+" MPU="+get(cpu,"currentMPU"));
   cpu.getMethod("mpuStart").invoke(null);
  }else if(a[0].equals("dump")){
   int addr=Integer.decode(a[2]),len=Integer.decode(a[3]);
   Files.write(Path.of(a[1]),Arrays.copyOfRange(m,addr,addr+len));
  }else if(a[0].equals("time")){
   System.out.println("TIME emulated_ps="+get(cpu,"mpuClockTime")+" MHz="+get(cpu,"mpuClockMHz")+" MPU="+get(cpu,"currentMPU"));
  }else if(a[0].equals("status")){
   System.out.printf("PC=%08x SR=%04x R=%s%n",get(cpu,"regPC"), (int)get(cpu,"regSRS")|(int)get(cpu,"regSRI")|(int)get(cpu,"regCCR"),Arrays.toString((int[])get(cpu,"regRn")));
  }else if(a[0].equals("stop")){cpu.getMethod("mpuStop",String.class).invoke(null,(Object)null);
  }else if(a[0].equals("text")){Class.forName("xeij.TextCopy").getMethod("txcCopy").invoke(null);
  }else throw new IllegalArgumentException(Arrays.toString(a));
 }
 public static void premain(String args,Instrumentation i){
  Path cmd=Path.of(args);
  Thread t=new Thread(()->{for(;;){try{
   Thread.sleep(100); if(!Files.exists(cmd))continue;
   var lines=Files.readAllLines(cmd);Files.delete(cmd);
   for(String s:lines){String[] a=s.trim().split("\\s+");
    javax.swing.SwingUtilities.invokeAndWait(()->{try{action(a);}catch(Throwable e){e.printStackTrace();}});
   }
  }catch(Throwable e){e.printStackTrace();}}},"pro68k-debugger");t.setDaemon(true);t.start();
 }
}
