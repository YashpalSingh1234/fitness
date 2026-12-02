package org.fit60.fit60;

import android.content.Context;
import android.net.Uri;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public final class FileBridge {
    public static boolean read(Context context, Uri document, String path, long maximum) {
        try (InputStream input = context.getContentResolver().openInputStream(document);
             OutputStream output = new FileOutputStream(path)) {
            return transfer(input, output, maximum);
        } catch (IOException | SecurityException error) {
            return false;
        }
    }

    public static boolean write(Context context, Uri document, String path) {
        try (InputStream input = new FileInputStream(path);
             OutputStream output = context.getContentResolver().openOutputStream(document, "wt")) {
            return transfer(input, output, Long.MAX_VALUE);
        } catch (IOException | SecurityException error) {
            return false;
        }
    }

    private static boolean transfer(InputStream input, OutputStream output, long maximum) throws IOException {
        if (input == null || output == null) {
            return false;
        }
        byte[] buffer = new byte[16384];
        long total = 0;
        int count;
        while ((count = input.read(buffer)) != -1) {
            total += count;
            if (total > maximum) {
                return false;
            }
            output.write(buffer, 0, count);
        }
        return true;
    }
}
