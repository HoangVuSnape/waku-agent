package vn.iris.offline;

import android.app.*;
import android.content.*;
import android.media.*;
import android.os.*;
import android.util.Base64;
import java.nio.ByteBuffer;


public class Listener extends Service {
    static volatile String status="Bấm Bật nghe. Lần đầu, nói 3 lần theo hướng dẫn ở nơi yên tĩnh.";
    static volatile boolean active;
    static volatile int greeted, missed;
    private volatile boolean done;
    private Thread worker;
    private final Wake wake=new Wake();

    @Override public IBinder onBind(Intent i) { return null; }
    @Override public int onStartCommand(Intent intent,int flags,int id) {
        if ("stop".equals(intent.getAction())) { stopSelf(); return START_NOT_STICKY; }
        if (worker!=null) return START_NOT_STICKY;
        if (active) { stopSelf(); return START_NOT_STICKY; }
        NotificationManager manager=getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel("mic","Nghe ngoại tuyến",
            NotificationManager.IMPORTANCE_LOW));
        PendingIntent open=PendingIntent.getActivity(this,0,new Intent(this,Home.class),
            PendingIntent.FLAG_IMMUTABLE);
        PendingIntent stop=PendingIntent.getService(this,1,new Intent(this,Listener.class)
            .setAction("stop"),PendingIntent.FLAG_IMMUTABLE);
        startForeground(1,new Notification.Builder(this,"mic")
            .setSmallIcon(android.R.drawable.ic_btn_speak_now).setContentTitle("Iris đang nghe trên máy")
            .setContentIntent(open).setOngoing(true).addAction(0,"Dừng",stop).build());
        greeted=missed=0;
        active=true;
        worker=new Thread(this::listen,"iris-listen");
        worker.start();
        return START_NOT_STICKY;
    }

    @Override public void onDestroy() {
        done=true;
        if (worker!=null) worker.interrupt();
        super.onDestroy();
    }

    private void listen() {
        PowerManager.WakeLock lock=getSystemService(PowerManager.class)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"iris:offline");
        AudioRecord mic=null;
        String end="Đã dừng nghe.";
        try {
            lock.acquire();
            SharedPreferences prefs=getSharedPreferences("voice",0);
            for(int i=0; i<3 && prefs.contains("s"+i); i++) {
                ByteBuffer data=ByteBuffer.wrap(Base64.decode(prefs.getString("s"+i,""),Base64.DEFAULT));
                float[][] frames=new float[data.remaining()/(4*Wake.BANDS)][Wake.BANDS];
                for(float[] frame:frames) for(int k=0;k<frame.length;k++) frame[k]=data.getFloat();
                wake.samples.add(frames);
            }
            int channel=AudioFormat.CHANNEL_IN_MONO, format=AudioFormat.ENCODING_PCM_16BIT;
            mic=new AudioRecord(MediaRecorder.AudioSource.MIC,16000,channel,format,
                Math.max(16000,AudioRecord.getMinBufferSize(16000,channel,format)));
            while (!done) {
                int n=wake.samples.size();
                status=n<3 ? "Mẫu "+(n+1)+"/3 · Nói “Chúc Ly ơi” một lần rồi nghỉ."
                    : "Đang chờ “Chúc Ly ơi”. Có thể khóa màn hình.";
                mic.startRecording();
                short[] clip=capture(mic);
                mic.stop();
                if (done) break;
                if (clip==null) { status="Câu quá ngắn hoặc dài. Thử lại."; Thread.sleep(600); continue; }
                if(n<3) {
                    wake.add(clip);
                    float[][] sample=wake.samples.get(n);
                    ByteBuffer data=ByteBuffer.allocate(sample.length*Wake.BANDS*4);
                    for(float[] frame:sample) for(float v:frame) data.putFloat(v);
                    prefs.edit().putString("s"+n,Base64.encodeToString(data.array(),Base64.NO_WRAP)).apply();
                    status="Đã lưu mẫu "+(n+1)+"/3";
                    Thread.sleep(800);
                } else if(wake.matches(clip)) {
                    status="Đã nghe · Đang chào";
                    MediaPlayer player=MediaPlayer.create(this,R.raw.greeting);
                    if(player==null) throw new IllegalStateException();
                    try {
                        player.start();
                        greeted++;
                        while(!done && player.isPlaying()) Thread.sleep(40);
                    } finally { player.release(); }
                    Thread.sleep(400);
                } else {
                    missed++;
                    status="Có tiếng nhưng chưa khớp câu gọi.";
                    Thread.sleep(300);
                }
            }
        } catch (InterruptedException stopped) {
            Thread.currentThread().interrupt();
        } catch (RuntimeException failure) {
            end="Không thu hoặc phát được âm thanh. Kiểm tra mic, loa và thử lại.";
        } finally {
            if(mic!=null) mic.release();
            if(lock.isHeld()) lock.release();
            status=end;
            new Handler(Looper.getMainLooper()).post(()->{
                active=false;
                stopSelf();
            });
        }
    }

    // 20 ms frames. Discard an overlong utterance until the next quiet gap.
    private short[] capture(AudioRecord mic) {
        short[] frame=new short[320];
        Speech speech=new Speech();
        while(!done) {
            if (mic.read(frame,0,frame.length)!=frame.length) throw new IllegalStateException();
            short[] sample=speech.accept(frame);
            if (sample!=null) return sample.length==0 ? null : sample;
        }
        return null;
    }
}
