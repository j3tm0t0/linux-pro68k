/* GPL-2.0: real TCP serial terminal used for interactive tests and screenshots. */
import javax.swing.*;
import java.awt.*;
import java.awt.image.BufferedImage;
import java.net.*;
import java.nio.file.*;
import java.io.*;
public class SerialConsole {
 public static void main(String[] args)throws Exception {
  int port=Integer.parseInt(args[0]);Path dir=Path.of(args[1]);Files.createDirectories(dir);
  Socket socket=new Socket("127.0.0.1",port);
  OutputStream tx=socket.getOutputStream();
  JTextArea area=new JTextArea(34,110);area.setEditable(false);area.setFont(new Font(Font.MONOSPACED,Font.PLAIN,14));
  area.setBackground(new Color(20,24,29));area.setForeground(new Color(220,231,224));
  JTextField input=new JTextField();input.setFont(area.getFont());
  JFrame frame=new JFrame(System.getProperty("serial.title","X68000 MC68000 / 12 MiB / SCC-A 78125 8N1 — serial terminal"));
  JScrollPane scroll=new JScrollPane(area);frame.add(scroll,BorderLayout.CENTER);frame.add(input,BorderLayout.SOUTH);
  java.util.concurrent.atomic.AtomicBoolean closing=new java.util.concurrent.atomic.AtomicBoolean();
  Runnable close=()->{if(closing.compareAndSet(false,true)){try{socket.close();}catch(IOException ex){ex.printStackTrace();}SwingUtilities.invokeLater(frame::dispose);}};
  frame.pack();frame.setDefaultCloseOperation(JFrame.DO_NOTHING_ON_CLOSE);
  frame.addWindowListener(new java.awt.event.WindowAdapter(){public void windowClosing(java.awt.event.WindowEvent e){close.run();}});
  frame.setVisible(true);
  input.addActionListener(e->{try{send(tx,input.getText()+"\r");input.setText("");}catch(Exception ex){ex.printStackTrace();}});
  Thread commands=new Thread(()->{Path cmd=dir.resolve("serial.cmd");while(!closing.get())try{
   Thread.sleep(100);if(!Files.exists(cmd))continue;var lines=Files.readAllLines(cmd);Files.delete(cmd);
   for(String s:lines){if(s.equals("close")){close.run();return;}else if(s.startsWith("send "))send(tx,s.substring(5)+"\r");
    else if(s.startsWith("shot "))SwingUtilities.invokeAndWait(()->{try{
     BufferedImage image=new BufferedImage(frame.getWidth(),frame.getHeight(),BufferedImage.TYPE_INT_RGB);
     Graphics2D g=image.createGraphics();frame.paintAll(g);g.dispose();
     javax.imageio.ImageIO.write(image,"png",Path.of(s.substring(5)).toFile());
    }catch(Exception ex){ex.printStackTrace();}});
   }
  }catch(Exception ex){ex.printStackTrace();}},"serial-commands");commands.setDaemon(true);commands.start();
  try(OutputStream log=Files.newOutputStream(dir.resolve("console.log"))){
   byte[] buf=new byte[4096];int n;
   while((n=socket.getInputStream().read(buf))>=0){
    log.write(buf,0,n);log.flush();String str=new String(buf,0,n,java.nio.charset.StandardCharsets.US_ASCII).replace("\r","");
    System.out.print(str);System.out.flush();SwingUtilities.invokeLater(()->{area.append(str);area.setCaretPosition(area.getDocument().getLength());});
   }
  }catch(IOException ex){if(!closing.get())throw ex;}finally{close.run();}
 }
 static void send(OutputStream tx,String s)throws Exception{for(byte b:s.getBytes(java.nio.charset.StandardCharsets.US_ASCII)){tx.write(b);tx.flush();Thread.sleep(Long.getLong("serial.delay.ms",150L));}}
}
