package example.numenmodkeys;

import com.dwinovo.numen.api.NumenPlugins;
import net.minecraftforge.fml.ModList;
import net.minecraftforge.fml.common.Mod;

/**
 * Numen 按键补丁：把模组「客户端按键」才能触发的功能，做成 AI 同伴能直接调的动作。
 * 同伴是服务器里的假玩家，没有键盘；这里直接调用那些模组在服务器端处理按键的同一段代码。
 * Lua 里用法：modkey.ultimine.on() / off()，modkey.backpack.open()
 */
@Mod("numen_modkeys")
public final class NumenModKeys {
    public NumenModKeys() {
        NumenPlugins.register("modkey", numen -> {
            if (ModList.get().isLoaded("ftbultimine")) {
                numen.api("ultimine", "Vein mining = holding ALT (FTB Ultimine, 连锁挖矿). You have no keyboard, but this holds ALT for you: on(), numen.work.dig ONE block of the tree or ore vein (right tool in hand) and the whole group comes down, then off() right away - while on, every block you break takes its connected group, your owner's builds included. Whenever the owner says 连锁 / 按住ALT挖, use this.", UltimineApi.class);
            }
            if (ModList.get().isLoaded("sophisticatedbackpacks")) {
                numen.api("backpack", "Backpack, the B key (Sophisticated Backpacks): open() opens the backpack on your back or in your inventory and returns its window (put/take/close), no need to hold it.", BackpackApi.class);
            }
        });
    }
}
