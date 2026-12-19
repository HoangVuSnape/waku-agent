package vn.iris.offline;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

// Compare short spectral sequences. This is a template detector, not speech recognition.
final class Wake {
    final List<float[][]> samples = new ArrayList<>();
    // Trial threshold from synthetic speech. Validate with real Vivo recordings.
    static final double MAX_DISTANCE = 0.135;
    static final int BANDS = 24;

    void add(short[] pcm) { samples.add(features(pcm)); }

    boolean matches(short[] pcm) {
        if (samples.size()!=3 || pcm.length < 6400 || pcm.length > 40000) return false;
        float[][] query = features(pcm);
        int votes = 0;
        for (float[][] reference : samples)
            if (distance(reference, query) < MAX_DISTANCE) votes++;
        return votes >= 2;
    }

    // 20 ms windows, 10 ms stride. Normalize log band energies for microphone gain.
    static float[][] features(short[] pcm) {
        float[][] frames = new float[(pcm.length-320)/160+1][BANDS];
        double[] window = new double[320];
        for (int i=0; i<frames.length; i++) {
            for (int j=0; j<320; j++)
                window[j] = pcm[i*160+j]*(0.54-0.46*Math.cos(2*Math.PI*j/319));
            float[] row = frames[i];
            double mean = 0;
            for (int k=0; k<BANDS; k++) {
                double power = 0;
                for (int bin=0; bin<4; bin++) {
                    double c = 2*Math.cos(2*Math.PI*(2+4*k+bin)/320);
                    double a=0, b=0;
                    for (double v : window) {
                        double next = v+c*a-b;
                        b=a;
                        a=next;
                    }
                    power += a*a+b*b-c*a*b;
                }
                row[k] = (float)Math.log(1e6+power);
                mean += row[k]/BANDS;
            }
            double norm=1e-6;
            for (int k=0; k<BANDS; k++) {
                row[k] -= mean;
                norm += row[k]*row[k];
            }
            for (int k=0; k<BANDS; k++) row[k] /= Math.sqrt(norm);
        }
        return frames;
    }

    // Dynamic time warping tolerates small speed changes between recordings.
    static double distance(float[][] a, float[][] b) {
        if (a.length > b.length*1.65 || b.length > a.length*1.65) return 1;
        double[] prev = new double[b.length+1];
        Arrays.fill(prev, Double.POSITIVE_INFINITY);
        prev[0]=0;
        for (float[] frame : a) {
            double[] next = new double[b.length+1];
            next[0]=Double.POSITIVE_INFINITY;
            for (int j=1; j<=b.length; j++) {
                double cost=1;
                for (int k=0; k<BANDS; k++) cost -= frame[k]*b[j-1][k];
                next[j]=cost+Math.min(prev[j-1],Math.min(prev[j],next[j-1]));
            }
            prev=next;
        }
        return prev[b.length]/Math.max(a.length,b.length);
    }
}
