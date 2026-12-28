// Discord refuses the bot for good. The original keeps asking the game, another program may end with an error.
export default Object.assign([
  {name:'refused',act:lab=>lab.close(4014),pause:800,ends:{code:1,signal:null}},
  {name:'job after close',jobs:true,game:{'GET notifications/pending':{events:[]}}},
  {name:'stop after close',signal:'SIGTERM'}
],{heartbeat:400})
