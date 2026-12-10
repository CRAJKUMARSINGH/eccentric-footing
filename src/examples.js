export const blankLoad = {p:0,x:0,y:0,hx:0,hy:0,h:0,mx:0,my:0};

export const examples = {
  corner: {label:'Two columns, one at +X / +Y corner', length:3,width:2,weight:150,
    loads:[{...blankLoad,p:450,x:1.3,y:0.8},{...blankLoad,p:300}]},
  edge: {label:'Column flush with +X edge', length:3,width:2,weight:150,
    loads:[{...blankLoad,p:450,x:1.3}]},
  biaxial: {label:'Biaxial workbook · row 20',  length:6.5,width:6.75,weight:2478.50625,
    loads:[{...blankLoad,p:721.07,my:200,mx:2000}]},
  spread: {label:'Spread footing · net pier loads', length:2.4384,width:1.524,weight:131.667359812,
    loads:[{...blankLoad,p:359.594235378,hx:88.964432305,h:1.524}]},
  uniaxial: {label:'Biaxial workbook · uniaxial', length:2.8,width:2.8,weight:256.592,
    loads:[{...blankLoad,p:12,my:81}]},
};
