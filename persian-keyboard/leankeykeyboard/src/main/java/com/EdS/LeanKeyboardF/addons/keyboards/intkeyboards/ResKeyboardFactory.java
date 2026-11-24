package com.EdS.LeanKeyboardF.addons.keyboards.intkeyboards;

import android.content.Context;
import android.inputmethodservice.Keyboard;
import android.util.Log;
import com.EdS.LeanKeyboardF.addons.keyboards.KeyboardBuilder;
import com.EdS.LeanKeyboardF.addons.keyboards.KeyboardFactory;
import com.EdS.LeanKeyboardF.addons.keyboards.KeyboardInfo;
import com.EdS.LeanKeyboardF.utils.LeanKeyPreferences;
import com.EdS.LeanKeyboardF.R;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public class ResKeyboardFactory implements KeyboardFactory {
    private static final String TAG = ResKeyboardFactory.class.getSimpleName();
    private final Context mContext;
    public ResKeyboardFactory(Context ctx) {
        mContext = ctx;
    }

    @Override
    public List<? extends KeyboardBuilder> getAllAvailableKeyboards(Context context) {
        List<KeyboardBuilder> result = new ArrayList<>();
        List<KeyboardInfo> infos = ResKeyboardInfo.getAllKeyboardInfos(context);

        for (final KeyboardInfo info : infos) {
            if (info.isEnabled()) {
                result.add(createKeyboard(info));
            }
        }

        // at least one kbd should be enabled
        if (result.isEmpty()) {
            KeyboardInfo defaultKbd = findDefaultKeyboard(infos);
            result.add(createKeyboard(defaultKbd));
            defaultKbd.setEnabled(true);
            //ResKeyboardInfo.updateAllKeyboardInfos(mContext, infos);
        }

        return result;
    }

    private KeyboardInfo findDefaultKeyboard(List<KeyboardInfo> infos) {
        KeyboardInfo defaultKeyboard = infos.get(0);

        if (LeanKeyPreferences.instance(mContext).getAutodetectLayout()) {
            Locale defaultLocale = Locale.getDefault();
            String lang = defaultLocale.getLanguage();

            for (final KeyboardInfo info : infos) {
                if (info.getLangCode().startsWith(lang)) {
                    defaultKeyboard = info;
                    break;
                }
            }
        }

        return defaultKeyboard;
    }

    /**
     * NOTE: create keyboard from xml data
     */
    private KeyboardBuilder createKeyboard(final KeyboardInfo info) {
        return new KeyboardBuilder() {
            private final String langCode = info.getLangCode();

            @Override
            public Keyboard createAbcKeyboard() {
                String prefix = info.isAzerty() ? "azerty_" : (info.isAbc() ? "abc_" : "qwerty_");
                int kbResId = mContext.getResources().getIdentifier(prefix + langCode, "xml", mContext.getPackageName());
                Keyboard keyboard = new Keyboard(mContext, kbResId);
                Log.d(TAG, "Creating keyboard... " + info.getLangName());
                return keyboard;
            }

            @Override
            public Keyboard createSymKeyboard() {
                Keyboard keyboard = new Keyboard(mContext, R.xml.sym_en_us);
                return keyboard;
            }

            @Override
            public Keyboard createNumKeyboard() {
                return new Keyboard(mContext, R.xml.number);
            }
        };
    }

    @Override
    public boolean needUpdate() {
        return ResKeyboardInfo.needUpdate();
    }

}
