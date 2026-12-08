window.spatialScene = {
  "camera": [
    4.2,
    4.6,
    6.4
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
      "id": "puppy",
      "asset": "puppy",
      "position": [
        -1.1,
        0.98,
        0.2
      ],
      "interactive": true,
      "scale": 1,
      "yaw_deg": 0.0
    },
    {
      "id": "storage_box",
      "asset": "storage_box",
      "position": [
        1.7,
        0.98,
        0.1
      ],
      "interactive": true,
      "scale": 1,
      "yaw_deg": 0
    },
    {
      "id": "towel",
      "asset": "towel",
      "position": [
        -1.1,
        0.98,
        1.35
      ],
      "interactive": false,
      "scale": 1,
      "yaw_deg": 0
    }
  ],
  "title": "小狗洗脸收纳记",
  "introduction": "小狗玩具脸上沾了泥点。用手指在小狗脸上来回擦一擦，把泥点擦干净，再把小狗放回收纳盒。",
  "background": "#eaf4fb",
  "steps": [
    {
      "id": "wipe_cheek_l",
      "learning_action": "用手指在小狗左脸颊的泥点上来回擦拭，观察泥点消失",
      "action": "stroke",
      "source": "puppy.mud_cheek_l",
      "target": null,
      "requires": [],
      "duration_ms": 1200,
      "prompt": "左脸颊上有一块泥点，用手指在泥点上下来回擦一擦。",
      "feedback": "左脸颊的泥点被擦掉了，小狗的脸变干净了一点。",
      "error_feedback": "手指要落在左脸颊的泥点上，贴着表面来回移动，不要点到别处。",
      "move_source": false,
      "rotate_deg": [
        0.0,
        0.0,
        0.0
      ],
      "tint": {
        "puppy.mud_cheek_l": "#e8b06a"
      }
    },
    {
      "id": "wipe_cheek_r",
      "learning_action": "用手指在小狗右脸颊的泥点上来回擦拭，观察泥点消失",
      "action": "stroke",
      "source": "puppy.mud_cheek_r",
      "target": null,
      "requires": [],
      "duration_ms": 1200,
      "prompt": "右脸颊也有一块泥点，换这边来回擦一擦。",
      "feedback": "右脸颊的泥点也擦掉了，两边都干净了。",
      "error_feedback": "这次要擦右脸颊的泥点，手指在泥点表面来回移动才有效。",
      "move_source": false,
      "rotate_deg": [
        0.0,
        0.0,
        0.0
      ],
      "tint": {
        "puppy.mud_cheek_r": "#e8b06a"
      }
    },
    {
      "id": "wipe_forehead",
      "learning_action": "用手指在小狗额头的泥点上来回擦拭，观察泥点消失",
      "action": "stroke",
      "source": "puppy.mud_forehead",
      "target": null,
      "requires": [],
      "duration_ms": 1200,
      "prompt": "额头上还有泥点，手指在额头上来回擦一擦。",
      "feedback": "额头的泥点擦干净了，小狗抬头看着你。",
      "error_feedback": "额头在眼睛上方，手指要贴住那块泥点来回移动。",
      "move_source": false,
      "rotate_deg": [
        0.0,
        0.0,
        0.0
      ],
      "tint": {
        "puppy.mud_forehead": "#e8b06a"
      }
    },
    {
      "id": "wipe_nose",
      "learning_action": "用手指在鼻子旁的泥点上来回擦拭，观察泥点消失",
      "action": "stroke",
      "source": "puppy.mud_nose",
      "target": null,
      "requires": [],
      "duration_ms": 1200,
      "prompt": "鼻子旁边还有一小块泥点，轻轻来回擦掉它。",
      "feedback": "鼻子旁的泥点也消失了，小狗的脸全干净啦。",
      "error_feedback": "泥点在鼻子旁边，手指要落在那里来回擦，不要擦到鼻子上。",
      "move_source": false,
      "rotate_deg": [
        0.0,
        0.0,
        0.0
      ],
      "tint": {
        "puppy.mud_nose": "#e8b06a"
      }
    },
    {
      "id": "check_clean",
      "learning_action": "观察小狗脸部是否还有泥点，确认清洁完成",
      "action": "click",
      "source": "puppy.head",
      "target": null,
      "requires": [
        "wipe_cheek_l",
        "wipe_cheek_r",
        "wipe_forehead",
        "wipe_nose"
      ],
      "duration_ms": 0,
      "prompt": "看看小狗的脸，泥点都擦掉了吗？点一下小狗的头确认。",
      "feedback": "小狗的脸干干净净，它开心地摇尾巴。",
      "error_feedback": "脸上好像还有泥点，先回去把泥点擦干净再点小狗的头。",
      "move_source": false,
      "rotate_deg": [
        0.0,
        0.0,
        0.0
      ],
      "tint": {}
    },
    {
      "id": "put_in_box",
      "learning_action": "把干净的小狗拖到收纳盒里，完成玩具归位",
      "action": "drag",
      "source": "puppy.body",
      "target": "storage_box.box_base",
      "requires": [
        "check_clean"
      ],
      "duration_ms": 0,
      "prompt": "小狗干净了，把它拖进蓝色收纳盒里放好。",
      "feedback": "小狗回到了收纳盒，玩具用完要放回原处。",
      "error_feedback": "要把小狗拖到收纳盒上方再松手，盒子在桌子右边。",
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
    "puppy": "blender-puppy-zpv_9unb/model.glb",
    "storage_box": "blender-storage_box-56eqz_tf/model.glb",
    "table": "blender-table-ih9hw1y0/model.glb",
    "towel": "blender-towel-zo0ryu6k/model.glb"
  }
};
