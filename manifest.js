window.KINETIC_MANIFEST = {
  "schemaVersion": 1,
  "storyId": "kinetic-demo",
  "title": "Kinetic demo",
  "width": 960,
  "height": 540,
  "characters": {
    "Ines": {
      "nameColor": "#7fd6c2",
      "textColor": "#f6dca8"
    }
  },
  "boxes": {
    "phone": {
      "x": 358,
      "y": 73,
      "width": 244,
      "height": 388,
      "size": 19,
      "color": "#1c1c1e",
      "nameColor": "#6e6e73",
      "history": true,
      "gap": 8,
      "bubbles": {
        "in": {
          "file": "bubble-in.png",
          "border": {
            "left": 16,
            "top": 16,
            "right": 16,
            "bottom": 16
          },
          "padding": {
            "left": 12,
            "top": 6,
            "right": 12,
            "bottom": 6
          }
        },
        "out": {
          "file": "bubble-out.png",
          "border": {
            "left": 16,
            "top": 16,
            "right": 16,
            "bottom": 16
          },
          "padding": {
            "left": 12,
            "top": 6,
            "right": 12,
            "bottom": 6
          },
          "color": "#ffffff"
        }
      }
    }
  },
  "items": [
    {
      "id": "intro-title",
      "type": "image",
      "file": "intro-title.jpg",
      "text": "Kinetic demo. Every line explains what you are seeing. Space shows the next item; the mouse wheel scrolls back and forth through what you have read; Esc shows the keys and settings."
    },
    {
      "id": "text-speech",
      "type": "image",
      "file": "text-speech.jpg",
      "speaker": "Mei",
      "text": "Spoken dialogue: the speaker's name, Mei, sits above it."
    },
    {
      "id": "text-thought",
      "type": "text",
      "speaker": "Mei",
      "thought": true,
      "text": "A thought: unspoken, so it is drawn differently from speech."
    },
    {
      "id": "text-narration",
      "type": "text",
      "text": "Narration has no name. Press h to hide all text; press h again to bring it back."
    },
    {
      "id": "text-bare",
      "type": "image",
      "file": "text-bare.jpg"
    },
    {
      "id": "anim-orbit",
      "type": "animation",
      "frames": [
        "anim-orbit.f000.jpg",
        "anim-orbit.f001.jpg",
        "anim-orbit.f002.jpg",
        "anim-orbit.f003.jpg"
      ],
      "fps": 8,
      "loopCount": 2,
      "text": "An animation: four pictures at 8 per second, shown twice, then it rests on the last one."
    },
    {
      "id": "video-chain",
      "type": "video",
      "file": "video-chain.mp4",
      "poster": "video-chain.poster.jpg",
      "durationSeconds": 2.0,
      "text": "A video. It keeps looping while this line and the next two are read."
    },
    {
      "id": "video-chain-2",
      "type": "text",
      "speaker": "Theo",
      "text": "Second line of the chain: the same clip plays on underneath."
    },
    {
      "id": "video-chain-3",
      "type": "text",
      "thought": true,
      "text": "Third line, a thought. Scroll back onto the video to see its still poster."
    },
    {
      "id": "chain-still",
      "type": "image",
      "file": "chain-still.jpg"
    },
    {
      "id": "chain-still-2",
      "type": "text",
      "speaker": "Theo",
      "text": "Lines can chain over a still picture too."
    },
    {
      "id": "chain-still-3",
      "type": "text",
      "thought": true,
      "text": "A thought over the same still."
    },
    {
      "id": "video-loops",
      "type": "video",
      "file": "video-loops.mp4",
      "poster": "video-loops.poster.jpg",
      "durationSeconds": 1.0,
      "loopCount": 3,
      "text": "Loop count 3: three passes."
    },
    {
      "id": "video-hold",
      "type": "video",
      "file": "video-hold.webm",
      "poster": "video-hold.poster.jpg",
      "durationSeconds": 2.0,
      "holdSeconds": 4,
      "text": "A WebM clip held 4 s, looping in the background."
    },
    {
      "id": "range-a",
      "type": "video",
      "file": "range-clip.mp4",
      "poster": "range-a.poster.jpg",
      "durationSeconds": 2.0,
      "startSeconds": 0.0,
      "endSeconds": 1.0,
      "loopCount": 1,
      "text": "One video file, first range: seconds 0 to 1 (green, then violet)."
    },
    {
      "id": "range-b",
      "type": "video",
      "file": "range-clip.mp4",
      "poster": "range-b.poster.jpg",
      "durationSeconds": 2.0,
      "startSeconds": 1.0,
      "endSeconds": 2.0,
      "loopCount": 2,
      "loopStartSeconds": 1.5,
      "text": "Same file, seconds 1 to 2, shown twice. The repeat restarts at 1.5 s, so it skips the rust part."
    },
    {
      "id": "look-dissolve",
      "type": "image",
      "file": "look-dissolve.jpg",
      "transition": {
        "kind": "dissolve",
        "seconds": 1
      },
      "text": "This picture dissolved in over the one before, in one second. A transition never holds up the text."
    },
    {
      "id": "look-speaker",
      "type": "text",
      "speaker": "Ines",
      "text": "Ines has colours of her own: one for her name, one for her lines."
    },
    {
      "id": "look-tags",
      "type": "text",
      "speaker": "Ines",
      "text": "Ren'Py text tags work too: {i}italic{/i} and {b}bold{/b}."
    },
    {
      "id": "look-fade",
      "type": "image",
      "file": "look-fade.jpg",
      "transition": {
        "kind": "fade",
        "out": 0.5,
        "hold": 0.25,
        "in": 0.5
      },
      "text": "A fade: the last picture went to black, the black held a moment, then this one came in."
    },
    {
      "id": "look-layers",
      "type": "image",
      "file": "look-layers.jpg",
      "layers": [
        {
          "file": "layer-mei.png",
          "x": 150,
          "y": 150,
          "width": 180,
          "height": 390
        },
        {
          "file": "layer-theo.png",
          "x": 630,
          "y": 150,
          "width": 180,
          "height": 390
        }
      ],
      "text": "A layered picture: Mei and Theo are pictures of their own, drawn over the room where the manifest places them."
    },
    {
      "id": "look-video-sprite",
      "type": "video",
      "file": "look-video.mp4",
      "poster": "look-video.poster.jpg",
      "durationSeconds": 1.0,
      "layers": [
        {
          "file": "layer-theo.png",
          "x": 630,
          "y": 150,
          "width": 180,
          "height": 390
        }
      ],
      "speaker": "Theo",
      "text": "A picture over a video: I am a layer drawn over the playing video, as over a still."
    },
    {
      "id": "look-push",
      "type": "image",
      "file": "look-street.jpg",
      "motion": {
        "tracks": {
          "zoom": {
            "from": 1,
            "steps": [
              {
                "to": 1.2,
                "seconds": 12,
                "ease": "linear"
              }
            ]
          }
        }
      },
      "text": "Motion: a slow push-in. The picture zooms on while this line and the next two are read, and never holds up the text."
    },
    {
      "id": "look-push-2",
      "type": "text",
      "text": "Each moving property is a track, as in Ren'Py's ATL: here the zoom, from 1 to 1.2 over 12 seconds."
    },
    {
      "id": "look-push-3",
      "type": "text",
      "text": "Reading on keeps one clock across these lines; the wheel back starts it again. Reduced motion shows its end."
    },
    {
      "id": "look-shake",
      "type": "text",
      "shake": {
        "axis": "x",
        "amplitude": 12,
        "seconds": 0.275,
        "period": 0.1
      },
      "text": "A shake, Ren'Py's hpunch: the picture jumps as this line comes in, while the text band stays still."
    },
    {
      "id": "look-wipe",
      "type": "image",
      "file": "look-dusk.jpg",
      "transition": {
        "kind": "wipe",
        "direction": "right",
        "seconds": 1
      },
      "text": "A wipe: an edge moving right uncovers the new picture, Ren'Py's wiperight."
    },
    {
      "id": "look-iris",
      "type": "image",
      "file": "look-street.jpg",
      "transition": {
        "kind": "iris",
        "direction": "out",
        "seconds": 1
      },
      "text": "An iris: the new picture opens out from the middle, Ren'Py's irisout."
    },
    {
      "id": "look-sweep",
      "type": "image",
      "file": "look-dusk.jpg",
      "transition": {
        "kind": "imageDissolve",
        "mask": "look-mask.png",
        "seconds": 1.5,
        "ramp": 64
      },
      "text": "An image dissolve: a grey mask picture says where the new picture comes in first, white before black."
    },
    {
      "id": "look-pixellate",
      "type": "image",
      "file": "look-street.jpg",
      "transition": {
        "kind": "pixellate",
        "seconds": 1,
        "steps": 5
      },
      "text": "A pixellation: the old picture breaks into blocks, and the new one comes back out of them."
    },
    {
      "id": "pace-timed",
      "type": "image",
      "file": "pace-lamp.jpg",
      "transition": {
        "kind": "dissolve",
        "seconds": 0.5
      },
      "moveOn": 2.5
    },
    {
      "id": "pace-timed-2",
      "type": "text",
      "text": "That picture moved on by itself, as a game's timed pause does. Space ends one early; the wheel passes over it."
    },
    {
      "id": "pace-flip",
      "type": "animation",
      "frames": [
        "pace-flip.f000.jpg",
        "pace-flip.f001.jpg",
        "pace-flip.f002.jpg",
        "pace-flip.f003.jpg",
        "pace-flip.f004.jpg",
        "pace-flip.f005.jpg",
        "pace-flip.f006.jpg",
        "pace-flip.f007.jpg"
      ],
      "fps": 10,
      "loopCount": 1,
      "holdLastFrame": true,
      "moveOn": "media"
    },
    {
      "id": "pace-flip-2",
      "type": "text",
      "text": "A flip-book: its pictures played once and moved on by themselves. This line waits over the last one."
    },
    {
      "id": "pace-parts",
      "type": "text",
      "text": "A line in parts.{w} Space shows the next part,{w=1.5} and this one came by itself.{p}The rest of the line, on a line of its own."
    },
    {
      "id": "pace-shake",
      "type": "image",
      "file": "pace-lamp.jpg",
      "transition": {
        "kind": "dissolve",
        "seconds": 0.5
      },
      "shake": {
        "axis": "y",
        "amplitude": 10,
        "seconds": 0.275,
        "period": 0.1,
        "delay": 0.5
      },
      "text": "The room dissolved in, and only then did it shake: a shake can wait for its dissolve to end."
    },
    {
      "id": "look-chat",
      "type": "image",
      "file": "look-chat.jpg",
      "layers": [
        {
          "file": "layer-phone.png",
          "x": 330,
          "y": 15,
          "width": 300,
          "height": 510
        }
      ],
      "speaker": "Mei",
      "box": "phone",
      "text": "A chat in a text box: each line in its own bubble, on the phone's screen."
    },
    {
      "id": "look-chat-2",
      "type": "text",
      "speaker": "Theo",
      "box": "phone",
      "side": "out",
      "text": "Mine sit on the other side, in blue."
    },
    {
      "id": "look-chat-3",
      "type": "text",
      "speaker": "Mei",
      "box": "phone",
      "text": "Earlier lines stay above. The wheel walks back through them."
    },
    {
      "id": "look-band",
      "type": "text",
      "text": "Back in the usual text band: a line outside the box ends the chat."
    },
    {
      "id": "floor-title",
      "type": "image",
      "file": "floor-title.jpg",
      "text": "Next: a clip with a minimum play time of 4.5 s. In auto mode its three short lines read fast, then the last waits for the clip. Space and tab never wait."
    },
    {
      "id": "floor-clip",
      "type": "video",
      "file": "floor-clip.mp4",
      "poster": "floor-clip.poster.jpg",
      "durationSeconds": 6.0,
      "minPlaySeconds": 4.5,
      "text": "Short line one."
    },
    {
      "id": "floor-2",
      "type": "text",
      "text": "Short line two."
    },
    {
      "id": "floor-3",
      "type": "text",
      "text": "Line three waits."
    },
    {
      "id": "branch-title",
      "type": "image",
      "file": "branch-title.jpg",
      "text": "Next: a decision. Route 1 continues the story and holds a nested decision; Routes 2 and 3 are endings. After a route ends you can pick another."
    },
    {
      "id": "branch-lead",
      "type": "image",
      "file": "branch-lead.jpg",
      "text": "Shared lead-in: every route starts after this. The decision opens when you press Space here."
    },
    {
      "id": "branch-decide",
      "type": "image",
      "file": "branch-decide.jpg"
    },
    {
      "id": "route1-start",
      "type": "image",
      "file": "route1-start.jpg",
      "speaker": "Mei",
      "text": "Route 1, first line. A nested decision opens after the next line."
    },
    {
      "id": "route1-nest",
      "type": "text",
      "speaker": "Theo",
      "text": "Route 1, second line: the nested decision hangs off this one."
    },
    {
      "id": "nest-continue",
      "type": "text",
      "text": "Nested 1a: when it ends, Route 1 carries on."
    },
    {
      "id": "nest-card",
      "type": "image",
      "file": "nest-card.jpg",
      "text": "A card closing 1a, marked carries: false: the line after it goes back to Route 1's picture.",
      "carries": false
    },
    {
      "id": "nest-return",
      "type": "text",
      "text": "Nested 1b: when it ends, the nested decision is offered again."
    },
    {
      "id": "route1-end",
      "type": "text",
      "text": "Route 1 again, after the nested decision. Its end leads to the shared ending section."
    },
    {
      "id": "route2-start",
      "type": "image",
      "file": "route2-start.jpg",
      "speaker": "Mei",
      "text": "Route 2: a separate path that does not rejoin the story."
    },
    {
      "id": "route2-end",
      "type": "text",
      "text": "Route 2 ends here: this is an ending. Space offers the routes again."
    },
    {
      "id": "route3-start",
      "type": "image",
      "file": "route3-start.jpg",
      "speaker": "Theo",
      "text": "Route 3: two doors, to open in either order."
    },
    {
      "id": "door-red",
      "type": "image",
      "file": "door-red.jpg",
      "text": "The red door. A confirmation opens after this line."
    },
    {
      "id": "red-go",
      "type": "text",
      "text": "Go on: you step into the red room, and the route carries on."
    },
    {
      "id": "red-back",
      "type": "text",
      "text": "Choose again: this route goes back to the two doors (returnTo)."
    },
    {
      "id": "red-end",
      "type": "text",
      "text": "The red room, done. If the blue door is unread, the interlude plays next."
    },
    {
      "id": "door-blue",
      "type": "image",
      "file": "door-blue.jpg",
      "text": "The blue door: one line, then the interlude, or the end of Route 3 once both doors are read."
    },
    {
      "id": "door-interlude",
      "type": "image",
      "file": "door-interlude.jpg",
      "text": "Interlude: it plays between the two doors, never after the second (a between-only span)."
    },
    {
      "id": "route3-end",
      "type": "text",
      "text": "Route 3 ends here, both doors read: another ending."
    },
    {
      "id": "after-start",
      "type": "image",
      "file": "after-start.jpg",
      "text": "Shared aftermath: reached by finishing Route 1. Return to main route jumps here once Route 1 is done."
    },
    {
      "id": "after-end",
      "type": "text",
      "text": "The end. Also try: u for unseen content, e for the end of what you have read, b and t for bookmarks, Esc for the keys and settings, a for auto-play, tab to skip what you have read."
    }
  ],
  "branches": [
    {
      "id": "nested",
      "after": "route1-nest",
      "prompt": "Nested decision inside Route 1:",
      "routes": [
        {
          "id": "nest-a",
          "label": "1a: carries on with Route 1",
          "start": "nest-continue",
          "end": "nest-card"
        },
        {
          "id": "nest-b",
          "label": "1b: comes back to this decision",
          "start": "nest-return",
          "end": "nest-return",
          "result": "return"
        }
      ],
      "continuingRoute": "nest-a",
      "continueAt": "route1-end"
    },
    {
      "id": "outer",
      "after": "branch-decide",
      "prompt": "Demo decision: which route?",
      "routes": [
        {
          "id": "route1",
          "label": "Route 1: continues the story",
          "start": "route1-start",
          "end": "route1-end",
          "result": "return",
          "picture": "route1-start.jpg"
        },
        {
          "id": "route2",
          "label": "Route 2: an ending",
          "start": "route2-start",
          "end": "route2-end",
          "result": "ending",
          "picture": "route2-start.jpg"
        },
        {
          "id": "route3",
          "label": "Route 3: two doors, an ending",
          "start": "route3-start",
          "end": "route3-end",
          "result": "ending",
          "picture": "route3-start.jpg"
        }
      ],
      "continuingRoute": "route1",
      "continueAt": "after-start"
    },
    {
      "id": "red-confirm",
      "after": "door-red",
      "prompt": "Open the red door?",
      "routes": [
        {
          "id": "red-go",
          "label": "Go on",
          "start": "red-go",
          "end": "red-go"
        },
        {
          "id": "red-back",
          "label": "Choose again",
          "start": "red-back",
          "end": "red-back",
          "result": "return",
          "returnTo": "doors",
          "filler": true
        }
      ],
      "continuingRoute": "red-go",
      "continueAt": "red-end"
    },
    {
      "id": "doors",
      "after": "route3-start",
      "prompt": "Route 3: which door first?",
      "routes": [
        {
          "id": "red",
          "label": "The red door",
          "start": "door-red",
          "end": "red-end",
          "result": "ending",
          "then": "interlude",
          "picture": "door-red-row.jpg"
        },
        {
          "id": "blue",
          "label": "The blue door",
          "start": "door-blue",
          "end": "door-blue",
          "result": "ending",
          "then": "interlude",
          "picture": "door-blue-row.jpg"
        }
      ],
      "shared": [
        {
          "id": "interlude",
          "start": "door-interlude",
          "end": "door-interlude",
          "result": "ending",
          "between": true
        }
      ]
    }
  ],
  "chapters": [
    {
      "id": "ch-lines",
      "label": "Lines and pictures",
      "start": "intro-title"
    },
    {
      "id": "ch-video",
      "label": "Video",
      "start": "video-chain"
    },
    {
      "id": "ch-look",
      "label": "Presentation",
      "start": "look-dissolve"
    },
    {
      "id": "ch-decisions",
      "label": "Decisions",
      "start": "branch-title"
    },
    {
      "id": "ch-doors",
      "label": "Route 3: two doors",
      "start": "route3-start"
    },
    {
      "id": "ch-after",
      "label": "Aftermath",
      "start": "after-start"
    }
  ]
};
