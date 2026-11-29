package com.halo.decomp;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.time.Instant;
import java.util.regex.Pattern;

/** Bounded local recording history. Never stores consent tokens, Intent data,
 * exception messages, footage, or account identifiers. Logging cannot stop play. */
final class RecordingLog {
    static final int MAX_BYTES=24*1024;
    private static final String CURRENT="recording-log.txt", PREVIOUS="recording-log.previous.txt";
    private static final Pattern PRIVATE=Pattern.compile("(?i)(password|authorization|bearer|secret|token|credential)");
    private static final Pattern IP=Pattern.compile("\\b(?:\\d{1,3}\\.){3}\\d{1,3}\\b");
    private static final Pattern EMAIL=Pattern.compile("(?i)\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}\\b");
    private RecordingLog(){}

    private static String clean(String text) {
        if(text==null)return "";
        if(PRIVATE.matcher(text).find())return "[redacted]";
        String line=EMAIL.matcher(IP.matcher(text).replaceAll("[IP]")).replaceAll("[email]")
            .replaceAll("[\\p{Cntrl}]"," ");
        return line.length()>280?line.substring(0,280):line;
    }
    static synchronized void append(File root,String event,String detail) {
        try {
            if(root==null||!root.isDirectory()||Files.isSymbolicLink(root.toPath())||
                event==null||!event.matches("[a-z0-9_-]{1,48}"))return;
            File file=new File(root,CURRENT),previous=new File(root,PREVIOUS);
            if(Files.isSymbolicLink(file.toPath())||Files.isSymbolicLink(previous.toPath()))return;
            byte[] bytes=(Instant.now()+" "+event+" "+clean(detail)+"\n").getBytes(StandardCharsets.UTF_8);
            if(file.length()+bytes.length>MAX_BYTES)
                Files.move(file.toPath(),previous.toPath(),StandardCopyOption.REPLACE_EXISTING);
            try(OutputStream out=Files.newOutputStream(file.toPath(),StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND,LinkOption.NOFOLLOW_LINKS)) {out.write(bytes);}
        }catch(IOException|RuntimeException ignored){/* Diagnostics never prevent a match. */}
    }
    static void failure(File root,String event,Throwable error) {
        String detail=error==null?"unknown":error.getClass().getSimpleName();
        if(error!=null&&error.getCause()!=null)detail+=" cause="+error.getCause().getClass().getSimpleName();
        append(root,event,detail);
    }
    static synchronized String report(File root) {
        StringBuilder text=new StringBuilder();
        if(root==null||Files.isSymbolicLink(root.toPath()))return "(Recording history unavailable.)\n";
        for(String name:new String[]{PREVIOUS,CURRENT}) {
            File file=new File(root,name);
            try {
                if(!Files.isRegularFile(file.toPath(),LinkOption.NOFOLLOW_LINKS)||file.length()>MAX_BYTES)continue;
                text.append("-- ").append(name).append(" --\n");
                // Sanitize again in case a player manually edited a local log.
                for(String line:new String(Files.readAllBytes(file.toPath()),StandardCharsets.UTF_8).split("\\r?\\n"))
                    text.append(clean(line)).append('\n');
            }catch(IOException|RuntimeException ignored){text.append("(Recording history unreadable.)\n");}
        }
        return text.length()==0?"(No recording history yet.)\n":text.toString();
    }
}
