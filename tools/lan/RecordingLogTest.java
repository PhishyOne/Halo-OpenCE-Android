package com.halo.decomp;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.Comparator;

public final class RecordingLogTest {
    static int checks;
    static void check(boolean value,String reason){checks++;if(!value)throw new AssertionError(reason);}
    public static void main(String[] args)throws Exception {
        Path root=Files.createTempDirectory("halo-recording-log"),outside=Files.createTempFile("halo-log-protected",".txt");
        try {
            RecordingLog.append(root.toFile(),"consent_granted","sdk=35");
            RecordingLog.append(root.toFile(),"encoder_error","what=1 extra=-1007");
            RecordingLog.failure(root.toFile(),"encoder_start_failed",new IOException("SECRET_SCREEN_CAPTURE_TOKEN"));
            RecordingLog.append(root.toFile(),"capture_gate","foreground=true\nFORGED EVENT");
            RecordingLog.append(root.toFile(),"privacy_check","connect 192.168.43.1 user@example.com");
            RecordingLog.append(root.toFile(),"privacy_check","token=DO_NOT_EXPORT");
            String report=RecordingLog.report(root.toFile());
            check(report.contains("encoder_error what=1 extra=-1007"),"Android error codes missing");
            check(report.contains("encoder_start_failed IOException"),"Failure class missing");
            check(!report.contains("SECRET_SCREEN_CAPTURE_TOKEN"),"Exception message leaked");
            check(!report.contains("\nFORGED EVENT"),"Injected log line accepted");
            check(!report.contains("192.168.43.1")&&!report.contains("user@example.com"),"Address leaked");
            check(!report.contains("DO_NOT_EXPORT"),"Consent or credential leaked");
            for(int i=0;i<2000;i++)RecordingLog.append(root.toFile(),"capture_progress","sample="+i+" bytes="+(i*1024));
            RecordingLog.append(root.toFile(),"final_marker","persisted");
            check(Files.size(root.resolve("recording-log.txt"))<=RecordingLog.MAX_BYTES,"Current log unbounded");
            check(Files.size(root.resolve("recording-log.previous.txt"))<=RecordingLog.MAX_BYTES,"Previous log unbounded");
            check(RecordingLog.report(root.toFile()).contains("final_marker persisted"),"Latest event lost on rotation");
            check(RecordingLog.report(root.toFile()).getBytes(StandardCharsets.UTF_8).length<=2*RecordingLog.MAX_BYTES+256,"Report unbounded");
            Files.writeString(outside,"PROTECTED");
            Files.delete(root.resolve("recording-log.txt"));Files.createSymbolicLink(root.resolve("recording-log.txt"),outside);
            RecordingLog.append(root.toFile(),"bad","should not write");
            check(Files.readString(outside).equals("PROTECTED"),"Log followed symlink");
            check(!RecordingLog.report(root.toFile()).contains("PROTECTED"),"Report followed symlink");
            RecordingLog.append(null,"test","unavailable");RecordingLog.append(outside.toFile(),"test","unavailable");
            check(!RecordingLog.report(null).isEmpty(),"Unavailable storage missing status");
            Files.delete(root.resolve("recording-log.txt"));
            try(RandomAccessFile f=new RandomAccessFile(root.resolve("recording-log.txt").toFile(),"rw")){f.setLength(RecordingLog.MAX_BYTES+1);}
            check(!RecordingLog.report(root.toFile()).contains("\u0000"),"Oversized manually edited log exported");
            System.out.println("RecordingLogTest PASS ("+checks+" checks)");
        }finally {
            try(java.util.stream.Stream<Path> walk=Files.walk(root)) {walk.sorted(Comparator.reverseOrder()).forEach(p->{try{Files.delete(p);}catch(IOException e){throw new UncheckedIOException(e);}});}
            Files.deleteIfExists(outside);
        }
    }
}
