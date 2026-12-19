package vn.iris.offline;

import java.util.Arrays;

// A single utterance of 20 ms frames, terminated by 300 ms of quiet.
final class Speech {
    private final short[] clip=new short[48000];
    private int length, quiet;
    private double floor=90;

    short[] accept(short[] frame) {
        int count=frame.length;
        double sum=0;
        for(int i=0;i<count;i++) sum+=(double)frame[i]*frame[i];
        double rms=Math.sqrt(sum/count);
        boolean loud=rms>Math.max(250,3*floor);
        if(!loud && length==0) { floor=.95*floor+.05*rms; return null; }
        if(length+count<=clip.length) System.arraycopy(frame,0,clip,length,count);
        length=Math.min(clip.length,length+count);
        quiet=loud ? 0 : quiet+1;
        if(quiet>=15) {
            int speech=length-quiet*320;
            return speech<6400 || speech>40000 ? new short[0] : Arrays.copyOf(clip,speech);
        }
        return null;
    }
}
