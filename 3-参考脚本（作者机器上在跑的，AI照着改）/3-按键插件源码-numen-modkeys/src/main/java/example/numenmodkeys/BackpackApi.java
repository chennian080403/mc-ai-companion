package example.numenmodkeys;

import com.dwinovo.numen.core.tools.GuiOps;
import com.dwinovo.numen.sdk.Example;
import com.dwinovo.numen.sdk.Fn;
import com.dwinovo.numen.sdk.Note;
import com.dwinovo.numen.sdk.ServerCall;
import java.lang.reflect.Method;
import net.minecraft.server.level.ServerPlayer;
import net.p3pp3rf1y.sophisticatedbackpacks.network.BackpackOpenMessage;

public final class BackpackApi {
    private BackpackApi() {
    }

    private static volatile Method handle;

    @Fn("Press the open-backpack key: opens the first backpack you wear (back slot, chest) or carry, and returns its window.")
    @Example("local w = modkey.backpack.open(); w:put(\"minecraft:cobblestone\"); w:close()")
    @Note.All({
        @Note("Works while the backpack stays on your back: no need to take it in hand."),
        @Note("The window it returns is the same as numen.gui.view(): put, take, move, quick and close work on it.")
    })
    public static GuiOps.Window open(ServerCall call) {
        try {
        Method m = handle;
        if (m == null) {
            m = BackpackOpenMessage.class.getDeclaredMethod("handleMessage", ServerPlayer.class, BackpackOpenMessage.class);
            m.setAccessible(true);
            handle = m;
        }
        // 跟真玩家按 B 时服务器收到的那条消息完全一样：不带槽位，找身上第一个背包打开
        m.invoke(null, call.her(), new BackpackOpenMessage());
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException("could not open the backpack: " + e, e);
        }
        return GuiOps.window(call.her());
    }
}
