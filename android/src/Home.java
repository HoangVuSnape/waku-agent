package vn.iris.offline;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.widget.*;

public class Home extends Activity {
    private TextView label;
    private final Runnable refresh = new Runnable() {
        public void run() {
            label.setText(Listener.status + "\nĐã chào " + Listener.greeted
                + " lần · Không khớp " + Listener.missed + " lần");
            label.postDelayed(this, 400);
        }
    };

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        LinearLayout box=new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(17);
        box.setPadding(36,60,36,60);
        TextView title=new TextView(this);
        title.setText("Chúc Ly ơi");
        title.setTextSize(32);
        box.addView(title);
        label=new TextView(this);
        label.setGravity(17);
        label.setTextSize(18);
        label.setMinLines(4);
        box.addView(label);
        Button start=new Button(this);
        start.setText("Bật nghe");
        start.setOnClickListener(v -> {
            String mic=Manifest.permission.RECORD_AUDIO;
            if (checkSelfPermission(mic)!=0 || (android.os.Build.VERSION.SDK_INT>=33 &&
                    checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=0)) {
                requestPermissions(android.os.Build.VERSION.SDK_INT>=33 ?
                    new String[]{mic, Manifest.permission.POST_NOTIFICATIONS} : new String[]{mic},1);
            } else begin();
        });
        box.addView(start);
        Button stop=new Button(this);
        stop.setText("Dừng nghe");
        stop.setOnClickListener(v -> stopService(new Intent(this,Listener.class)));
        box.addView(stop);
        Button clear=new Button(this);
        clear.setText("Xóa mẫu để học lại");
        clear.setOnClickListener(v -> {
            if (Listener.active) {
                Toast.makeText(this,"Dừng nghe trước khi xóa mẫu.",Toast.LENGTH_SHORT).show();
                return;
            }
            new android.app.AlertDialog.Builder(this).setMessage("Xóa các mẫu giọng trên máy?")
                .setNegativeButton("Hủy",null).setPositiveButton("Xóa",(d,i)->{
                    if (!Listener.active) {
                        getSharedPreferences("voice",0).edit().clear().apply();
                        Listener.status="Đã xóa mẫu. Bấm Bật nghe để học lại.";
                    }
                }).show();
        });
        box.addView(clear);
        ScrollView scroll=new ScrollView(this);
        scroll.addView(box);
        setContentView(scroll);
    }

    void begin() {
        try { startForegroundService(new Intent(this,Listener.class)); }
        catch (RuntimeException e) { Listener.status="Không thể bật mic. Kiểm tra quyền và thử lại."; }
    }
    @Override public void onRequestPermissionsResult(int id,String[] names,int[] grants) {
        super.onRequestPermissionsResult(id,names,grants);
        for (int g : grants) if (g!=0) {
            Listener.status="Cần quyền mic và thông báo. Kiểm tra Cài đặt ứng dụng.";
            return;
        }
        if (grants.length>0) begin();
    }
    @Override protected void onResume() { super.onResume(); refresh.run(); }
    @Override protected void onPause() { label.removeCallbacks(refresh); super.onPause(); }
}
