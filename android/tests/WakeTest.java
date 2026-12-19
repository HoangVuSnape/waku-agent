package vn.iris.offline;
public class WakeTest {
    static short[] tone(int base) {
        short[] x = new short[12800];
        for (int i=0; i<x.length; i++)
            x[i]=(short)(7000*Math.sin(2*Math.PI*(base+i/4000*150)*i/16000));
        return x;
    }
    public static void main(String[] args) {
        Speech speech=new Speech();
        short[] quiet=new short[320];
        for(int i=0;i<30;i++) if(speech.accept(quiet)!=null) throw new AssertionError();
        short[] loud=new short[320];
        java.util.Arrays.fill(loud,(short)2000);
        for(int i=0;i<40;i++) speech.accept(loud);
        for(int i=0;i<14;i++) if(speech.accept(quiet)!=null) throw new AssertionError();
        if(speech.accept(quiet).length!=12800) throw new AssertionError();
        Wake w=new Wake();
        if(w.matches(tone(405))) throw new AssertionError();
        for(int i=0;i<3;i++) w.add(tone(400+i));
        if(!w.matches(tone(405)) || w.matches(tone(2100)) ||
           w.matches(new short[12800]) || w.matches(tone(405 + 1500)))
            throw new AssertionError();
    }
}
