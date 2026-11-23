package example.numenmodkeys;

import com.dwinovo.numen.sdk.Example;
import com.dwinovo.numen.sdk.Fn;
import com.dwinovo.numen.sdk.Note;
import com.dwinovo.numen.sdk.ServerCall;
import dev.ftb.mods.ftbultimine.FTBUltimine;

public final class UltimineApi {
    private UltimineApi() {
    }

    public record Held(boolean on, String note) {
    }

    @Fn("Hold the vein-mining key down: from now on each block you break takes its whole connected group (ore vein, tree, patch) at once.")
    @Example("modkey.ultimine.on(); numen.work.dig({x = 120, y = 64, z = -35}); modkey.ultimine.off()")
    @Note.All({
        @Note("Turn it off again as soon as the vein is down: while on, EVERY block you break pulls its neighbours with it, including your owner's builds."),
        @Note("Needs the right tool in hand (axe for logs, pickaxe for ore) and costs hunger per block, like a real player.")
    })
    public static Held on(ServerCall call) {
        FTBUltimine.instance.setKeyPressed(call.her(), true);
        if (!FTBUltimine.instance.canUltimine(call.her())) {
            // 和真玩家一样的门槛：手里工具被禁用、饿到 0、冷却中，按住 ALT 也不会连锁
            return new Held(true, "ALT is held, but vein mining can't fire right now: check the tool in your main hand and that you are not starving (food > 0)");
        }
        return new Held(true, "vein mining held; break ONE block of the group now (numen.work.dig), then call modkey.ultimine.off()");
    }

    @Fn("Release the vein-mining key: blocks break one at a time again.")
    @Example("modkey.ultimine.off()")
    public static Held off(ServerCall call) {
        FTBUltimine.instance.setKeyPressed(call.her(), false);
        return new Held(false, "vein mining released");
    }
}
