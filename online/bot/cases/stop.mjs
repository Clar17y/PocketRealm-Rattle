const path = 'GET wiki/search'
export default [
  {name:'terminate interaction',command:'wiki',options:{query:'test'},game:{[path]:{delay:350,body:{results:[]}}},
    signal:'SIGTERM',inFlight:path},
  {name:'restart',start:true},
  {name:'interrupt job',jobs:true,game:{'GET notifications/pending':{delay:350,body:{events:[]}}},
    signal:'SIGINT',inFlight:'GET notifications/pending'}
]
