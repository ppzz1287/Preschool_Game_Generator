window.spatialScene = {
  "camera": [
    5.2,
    4.6,
    7.4
  ],
  "objects": [
    {
      "id": "table",
      "asset": "table",
      "position": [
        0.0,
        0.0,
        0.0
      ],
      "interactive": false,
      "scale": 1,
      "yaw_deg": 0
    },
    {
      "id": "rug",
      "asset": "rug",
      "position": [
        0.0,
        -0.02,
        0.0
      ],
      "interactive": false,
      "scale": 1,
      "yaw_deg": 0
    },
    {
      "id": "long_stand",
      "asset": "long_stand",
      "position": [
        -1.6,
        0.16,
        -0.6
      ],
      "interactive": true,
      "scale": 1,
      "yaw_deg": 0
    },
    {
      "id": "short_stand",
      "asset": "short_stand",
      "position": [
        1.6,
        0.16,
        -0.6
      ],
      "interactive": true,
      "scale": 1,
      "yaw_deg": 0
    },
    {
      "id": "long_brush",
      "asset": "long_brush",
      "position": [
        -1.6,
        0.16,
        0.9
      ],
      "interactive": true,
      "scale": 1,
      "yaw_deg": 0
    },
    {
      "id": "short_brush",
      "asset": "short_brush",
      "position": [
        1.6,
        0.16,
        0.9
      ],
      "interactive": true,
      "scale": 1,
      "yaw_deg": 0
    }
  ],
  "title": "长笔短笔回家啦",
  "introduction": "桌上有一支长画笔和一支短画笔，还有一长一短两个笔架。先比一比，再把每支画笔送回长度相符的笔架。",
  "background": "#eaf4f7",
  "steps": [
    {
      "id": "look_long",
      "learning_action": "观察长画笔，发现它比另一支画笔更长",
      "action": "click",
      "source": "long_brush",
      "target": null,
      "requires": [],
      "duration_ms": 0,
      "prompt": "点一点左边这支画笔，看看它有多长。",
      "feedback": "这支画笔从笔杆到笔尖都很长，比旁边那支长出一大截。",
      "error_feedback": "没点到画笔，请点画笔的笔杆或笔毛部分再试一次。",
      "move_source": false,
      "rotate_deg": [
        0.0,
        0.0,
        0.0
      ],
      "tint": {}
    },
    {
      "id": "look_short",
      "learning_action": "观察短画笔，发现它比长画笔短",
      "action": "click",
      "source": "short_brush",
      "target": null,
      "requires": [],
      "duration_ms": 0,
      "prompt": "再点一点右边这支画笔，和刚才那支比一比。",
      "feedback": "这支画笔短一些，笔杆和笔毛都更短。",
      "error_feedback": "没点到画笔，请点右边画笔的笔杆或笔毛部分。",
      "move_source": false,
      "rotate_deg": [
        0.0,
        0.0,
        0.0
      ],
      "tint": {}
    },
    {
      "id": "place_long",
      "learning_action": "把长画笔拖到长笔架，按长度匹配归位",
      "action": "drag",
      "source": "long_brush",
      "target": "long_stand",
      "requires": [
        "look_long",
        "look_short"
      ],
      "duration_ms": 0,
      "prompt": "长画笔该回哪个笔架？把它拖到你觉得合适的笔架上。",
      "feedback": "长画笔稳稳放进了长笔架，长度正好！",
      "error_feedback": "这个笔架太短，长画笔放不进去，画笔弹回原位。再比一比两支画笔和两个笔架的长短，重新拖一次。",
      "move_source": true,
      "rotate_deg": [
        0.0,
        0.0,
        0.0
      ],
      "tint": {}
    },
    {
      "id": "place_short",
      "learning_action": "把短画笔拖到短笔架，按长度匹配归位",
      "action": "drag",
      "source": "short_brush",
      "target": "short_stand",
      "requires": [
        "place_long"
      ],
      "duration_ms": 0,
      "prompt": "短画笔该回哪个笔架？把它拖到合适的笔架上。",
      "feedback": "短画笔放进了短笔架，两支画笔都回家啦！",
      "error_feedback": "这个笔架对短画笔来说太高了，画笔弹回原位。看看剩下哪个笔架和它一样短，再拖一次。",
      "move_source": true,
      "rotate_deg": [
        0.0,
        0.0,
        0.0
      ],
      "tint": {}
    }
  ],
  "models": {
    "long_brush": "blender-long_brush-iy51q7hp/model.glb",
    "short_brush": "blender-short_brush-oym8wig9/model.glb",
    "long_stand": "blender-long_stand-yz4mp3_2/model.glb",
    "short_stand": "blender-short_stand-9p3i48kp/model.glb",
    "table": "blender-table-gwxlvx69/model.glb",
    "rug": "blender-rug-w4gcv32m/model.glb"
  }
};
