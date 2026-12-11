#!/usr/bin/env python3
"""deep_ore.py starten, aber RCON über den lokalen SSH-Tunnel (F-025)."""
import sys
sys.path.insert(0, "/home/kai/workspace/minecraft-aibrain/scripts")
import deep_ore

deep_ore._ENV["AIBRAIN_MC_RCON_HOST"] = "127.0.0.1"
sys.argv = ["deep_ore.py",
            "--start", "700,64,-436",
            "--stairs", "700,62,-436;701,61,-436;700,60,-435;701,59,-435;700,58,-435;701,57,-435",
            "--tunnel", "700,57,-435;699,57,-435;698,57,-435;698,57,-434;698,57,-433",
            "--ores", "697,57,-433;697,56,-433",
            "--item", "minecraft:raw_iron"]
raise SystemExit(deep_ore.main())
