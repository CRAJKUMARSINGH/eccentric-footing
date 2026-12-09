from math import pi, sin, cos, tan, atan2
import numpy as np
from pyNumpy import py_sorti, py_sortt

from pyxll import xl_func, xl_arg, xl_return
from pyxll import xl_menu, get_active_object, xl_app, xl_macro
import time

@xl_func()
@xl_arg('xy_range', 'numpy_array')
@xl_arg('Out', 'int')
def SecProp(xy_range, Out = 0):

# Dim XYcells As Variant
# Dim n As Long, NumX As Long
# Dim X1 As Double, X2 As Double, Y1 As Double, Y2 As Double, XD As Double, YD As Double, YSum As Double
# Dim PropArray(1 To 14, 1 To 1) As Double
# Dim Area As Double, AX As Double, AY As Double, IXO As Double, IYO As Double, IXYO As Double, Xbar As Double, Ybar As Double
# Dim IXC As Double, IYC As Double, IXYC As Double, IU As Double, IV As Double, Theta As Double, a As Double
# Dim IXYORel As Double, IXYCRel As Double
    RelTol = 0.000000000001
    xy_range = xy_range[~np.isnan(xy_range).any(axis=1)]
    
    NumX = xy_range.shape[0]
     #Iterate index from 1 to 1 less than number of members
    Area = 0.
    AX = 0. 
    AY = 0. 
    IXO = 0. 
    IYO = 0. 
    IXYO = 0. 
    
    for n in range(0, NumX - 1):
        X1 = xy_range[n, 0]
        X2 = xy_range[(n + 1), 0]
        Y1 = xy_range[n, 1]
        Y2 = xy_range[(n + 1), 1]
        XD = X2 - X1
        YD = Y2 - Y1
        YSum = Y2 + Y1

        Area = Area + XD * YSum / 2
        AX = AX + XD / 2 * (Y1  ** 2 + YD * (Y1 + YD / 3))
        AY = AY - YD / 2 * (X1  ** 2 + XD * (X1 + XD / 3))
        IXO = IXO + XD * (Y1  ** 3 / 3 + YD  ** 3 / 36 + YD / 2 * (Y1 + YD / 3)  ** 2)
        IYO = IYO - YD * (X1  ** 3 / 3 + XD  ** 3 / 36 + XD / 2 * (X1 + XD / 3)  ** 2)
        IXYO = IXYO - X1  ** 2 * YD * (Y1 + Y2) / 4 - XD  ** 2 * YD  ** 2 / 72 - XD * YD * (2 * X1 + X2) * (2 * Y2 + Y1) / 18
    
    n = n+1
    X1 = xy_range[n, 0]
    X2 = xy_range[0, 0]
    Y1 = xy_range[n, 1]
    Y2 = xy_range[0, 1]
    XD = X2 - X1
    YD = Y2 - Y1


    if (abs(XD) + abs(YD)) > RelTol:
        YSum = Y2 + Y1
        Area = Area + XD * YSum / 2
        AX = AX + XD / 2 * (Y1  ** 2 + YD * (Y1 + YD / 3))
        AY = AY - YD / 2 * (X1  ** 2 + XD * (X1 + XD / 3))
        IXO = IXO + XD * (Y1  ** 3 / 3 + YD  ** 3 / 36 + YD / 2 * (Y1 + YD / 3)  ** 2)
        IYO = IYO - YD * (X1  ** 3 / 3 + XD  ** 3 / 36 + XD / 2 * (X1 + XD / 3)  ** 2)
        IXYO = IXYO - X1  ** 2 * YD * (Y1 + Y2) / 4 - XD  ** 2 * YD  ** 2 / 72 - XD * YD * (2 * X1 + X2) * (2 * Y2 + Y1) / 18

    Xbar = AY / Area
    Ybar = AX / Area
    IXC = IXO - Area * Ybar  ** 2
    IYC = IYO - Area * Xbar  ** 2
    IXYC = IXYO - Area * Xbar * Ybar

    if IXC > IYC:
        IXYORel = IXYO / IXC 
    else:
        IXYORel = IXYO / IYC
    if abs(IXYORel) < RelTol: IXYO = 0.

    a = -((IXC - IYC) * (IXC - IYC) / 4 + IXYC  ** 2)  ** 0.5
    IU = (IXC + IYC) / 2 + a
    IV = (IXC + IYC) / 2 - a
    if IXC > IYC: 
        IXYCRel = IXYC / IXC 
    else:
        IXYCRel = IXYC / IYC

    if abs(IXYCRel) > RelTol:
        Theta = 0.5 * (atan2(-2 * IXYC, (IYC - IXC)))
    else:
        IXYC = 0
        Theta = 0
    
    MinX = np.min(xy_range[:,0])
    MaxX = np.max(xy_range[:,0])
    MinY = np.min(xy_range[:,1])
    MaxY = np.max(xy_range[:,1])

    PropArray = np.zeros(18)
    Theta = Theta * 180 /  pi
    PropArray[0] = Area
    PropArray[1] = AX
    PropArray[2] = AY
    PropArray[3] = IXO
    PropArray[4] = IYO
    PropArray[5] = IXYO
    PropArray[6] = Xbar
    PropArray[7] = Ybar
    PropArray[8] = IXC
    PropArray[9] = IYC
    PropArray[10] = IXYC
    PropArray[11] = IU
    PropArray[12] = IV
    PropArray[13] = Theta
    PropArray[14] = MinX
    PropArray[15] = MaxX
    PropArray[16] = MinY
    PropArray[17] = MaxY

    if Out == 0:
        return PropArray
    elif Out > 0:
        return PropArray[Out-1]

@xl_func
@xl_arg('Rcoords', 'numpy_array')
@xl_arg('Axis', 'int')
def py_Rotate(Rcoords, Rotation, Axis, result = 0):
    return Rotate(Rcoords, Rotation, Axis, result)

@xl_func
@xl_arg('Rcoords', 'numpy_array')
def Rotate(Rcoords, Rotation, Axis, result = 0):
#  # Rotate about the origin, Rotation in radians
    Plane = np.zeros(2, dtype = int)
    if Rotation != 0:
        if Axis == 1:
            Plane[0] = 1
            Plane[1] = 2
        elif Axis == 2:
            Plane[0] = 2
            Plane[1] = 0
        elif Axis == 3:
            Plane[0] = 0
            Plane[1] = 1
        else:
            return "Invalid Axis"

        NumRows = Rcoords.shape[0]
         # Rotate
        for i in range(0, NumRows):
            try:
                if (Rcoords[i, Plane[0]] == 0 and Rcoords[i, Plane[1]] == 0) == False:
                    r = (Rcoords[i, Plane[0]]** 2 + Rcoords[i, Plane[1]]** 2)** 0.5
                    Theta = atan2(Rcoords[i, Plane[1]], Rcoords[i, Plane[0]])
                    Theta = Theta + Rotation
                    Rcoords[i, Plane[0]] = r * cos(Theta)
                    Rcoords[i, Plane[1]] = r * sin(Theta)
            except:
                pass
    if result == 0:
        return Rcoords
    else:
        return Rcoords[0, result-1]
    
@xl_func
@xl_arg('Rcoords', 'numpy_array')
def Rotate2(Rcoords, Rotation):
#  2D Rotate about the origin, Rotation in radians
    sinR = sin(Rotation)
    cosR = cos(Rotation)
    Rcoords2 = np.zeros((Rcoords.shape[0],2))
    Rcoords2[:,0] = Rcoords[:,0]*cosR - Rcoords[:,1]*sinR
    Rcoords2[:,1] = Rcoords[:,0]*sinR + Rcoords[:,1]*cosR    
    return Rcoords2

@xl_func
@xl_arg('Rcoords', 'numpy_array')
def RotateM(Rcoords, Rotation):
#  2D Rotate about the origin, Rotation in radians
    sinR = sin(Rotation)
    cosR = cos(Rotation)
    rotnA = np.array([[cosR, sinR],[-sinR, cosR]])
    Rcoords2 = np.matmul(Rcoords, rotnA)    
    return Rcoords2    

@xl_func()
@xl_arg('Rcoords', 'numpy_array')
@xl_arg('RotnPt', 'numpy_array')
@xl_arg('Axis', 'int')
def RotateC(Rcoords, Rotation, RotnPt, Axis, result = 0):
 # Rotate about RotnPt, Rotation in radians
    Tol = 0.000000000001
    NumRows = Rcoords.shape[0]
    if abs(Rcoords[0, 0] - Rcoords[NumRows-1, 0]) + abs(Rcoords[0, 1] - Rcoords[NumRows-1, 1]) < Tol: NumRows = NumRows - 1
    NumCCols = RotnPt.shape[1]
    NumRCols = Rcoords.shape[1]
    if RotnPt.shape[0] > RotnPt.shape[1]:
        Rotnpt2 = RotnPt
        RotnPt = np.zeros((1, NumCCols))
        RotnPt[0, :] = Rotnpt2[:, 0]
        NumCCols = RotnPt.shape[1]
    if NumRCols < NumCCols:
        NumCols = NumRCols
    else: 
        NumCols = NumCCols
    OCoords = np.zeros((NumRows, NumRCols))
    for i in range(0, NumRows):
        for j in range(0, NumCols):
            OCoords[i, j] = Rcoords[i, j] - RotnPt[0, j]
     
    OCoords = Rotate(OCoords, Rotation, Axis)
    for i in range(0, NumRows):
        for j in range(0, NumCols):
            OCoords[i, j] = OCoords[i, j] + RotnPt[0, j]
    OCoords[0:NumRows, NumCols:NumRCols] = Rcoords[0:NumRows, NumCols:NumRCols]
    if result < 0:
        return np.array([NumRows, NumCols, NumRCols, NumCCols])
    else:
        return OCoords

@xl_func()
@xl_arg('Rcoords', 'numpy_array')
@xl_arg('RotnPt', 'numpy_array', ndim=1)
@xl_arg('Axis', 'int')
def RotateC2(Rcoords, Rotation, RotnPt, Axis, result = 0):
 # Rotate about RotnPt, Rotation in radians; with numpy array calculations
    Tol = 0.000000000001
    NumRows = Rcoords.shape[0]
    if abs(Rcoords[0, 0] - Rcoords[NumRows-1, 0]) + abs(Rcoords[0, 1] - Rcoords[NumRows-1, 1]) < Tol: NumRows = NumRows - 1
    NumRCols = Rcoords.shape[1]    
    # if RotnPt.shape[0] > RotnPt.shape[1]:
    #     Rotnpt2 = RotnPt
    #     NumCCols = RotnPt.shape[0]
    #     RotnPt = np.zeros((1, NumCCols))
    #     RotnPt[0, :] = Rotnpt2[:, 0]
    try:
        RotnPt = RotnPt[0,:]
    except IndexError:
        pass
    NumCCols = RotnPt.shape[0]
    if NumRCols < NumCCols:
        NumCols = NumRCols
    else: 
        NumCols = NumCCols
    OCoords = Rcoords - RotnPt
    OCoords = Rotate2(OCoords, Rotation)
    OCoords = OCoords + RotnPt
    OCoords[0:NumRows, NumCols:NumRCols] = Rcoords[0:NumRows, NumCols:NumRCols]
    return OCoords

@xl_func()
@xl_arg('Rcoords', 'numpy_array')
@xl_arg('RotnPt', 'numpy_array')
def RotateCM(Rcoords, Rotation, RotnPt):
 # Rotate about RotnPt, Rotation in radians; with numpy array calculations
    OCoords = Rcoords - RotnPt
    OCoordsr = RotateM(OCoords, Rotation)    
    OCoordsr = OCoordsr + RotnPt
    return OCoordsr

@xl_func()
@xl_arg('xy', 'numpy_array')
@xl_arg('radians', 'float')
@xl_arg('origin', 'numpy_array', ndim=1)
def rotate_around_point_highperf(xy, radians, origin=(0, 0)):
    """Rotate a point around a given point.
    From: https://gist.github.com/LyleScott/
    I call this the "high performance" version since we're caching some
    values that are needed >1 time. It's less readable than the previous
    function but it's faster.
    """
    x = xy[:,0]
    y = xy[:,1]
    offset_x, offset_y = origin[:]
    adjusted_x = (x - offset_x)
    adjusted_y = (y - offset_y)
    cos_rad = cos(radians)
    sin_rad = sin(radians)
    qx = offset_x + cos_rad * adjusted_x + sin_rad * adjusted_y
    qy = offset_y + -sin_rad * adjusted_x + cos_rad * adjusted_y
    res = np.zeros((qx.shape[0],2))
    res[:,0] = qx
    res[:,1] = qy
    return res

@xl_func()
@xl_arg('Rcoords', 'numpy_array')
@xl_arg('RotnPt', 'numpy_array')
@xl_arg('its', 'int')
@xl_return('numpy_column')
def TimeRotate(Rcoords, Rotation, RotnPt, Axis, its = 10):
    times = np.zeros(7)
    stime = time.perf_counter()
    for i in range(its):
        defc = py_Rotate(Rcoords, Rotation, 3)
    times[0] = time.perf_counter()-stime
    stime = time.perf_counter()
    for i in range(its):
        defc = RotateC(Rcoords, Rotation, RotnPt,3)
    times[1] = time.perf_counter()-stime
    RotnPt2 = RotnPt[0]
    stime = time.perf_counter()
    for i in range(its):
        defc = rotate_around_point_highperf(Rcoords, Rotation, RotnPt2)
    times[2] = time.perf_counter()-stime
    stime = time.perf_counter()
    for i in range(its):
        defc = Rotate2(Rcoords, Rotation)
    times[3] = time.perf_counter()-stime
    stime = time.perf_counter()
    for i in range(its):
        defc = RotateC2(Rcoords, Rotation, RotnPt,3)
    times[4] = time.perf_counter()-stime
    stime = time.perf_counter()
    for i in range(its):
        defc = RotateM(Rcoords, Rotation)
    times[5] = time.perf_counter()-stime
    for i in range(its):
        defc = RotateCM(Rcoords, Rotation, RotnPt)
    times[6] = time.perf_counter()-stime
    return times


@xl_func()
@xl_arg('Coords', 'numpy_array')
def HIP_2(Coords):
 # Find IP of horizontal lines through a shape defined by node coordiantes
# Dim ip() As Double, IPCoordsS As Variant, ips As Variant, Xip() As Double, Yip() As Double, RowX As Double, RowY As Double, Row As Long, NumCols As Long
# Dim NumRows As Long, i As Long, j As Long, k As Long, m As Long, MinY As Double, MaxY As Double, NumLev As Long, NumTrap As Long, OutTrap() As Double
# Dim XDif As Double, YDif As Double, Slope1 As Double, Slope2 As Double, indx As Long, YDifP As Double, YDifN As Double, jp As Long, jn As Long
# Dim NumBase As Long, BaseX() As Double, NDif As Long

    Tol = 0.000000001
    ipcols = 30

    NumRows = Coords.shape[0]
    Xip = np.zeros((NumRows, ipcols + 2))

     #    Sort nodes by Y1 then X1, include index
    # IPCoordsS = Coords[Coords[:,0].argsort()]
    # IPCoordsS = IPCoordsS[IPCoordsS[:,1].argsort(kind = 'mergesort')]
    IPCoordsS = py_sorti(Coords, [1,0])
    
    NumRows = IPCoordsS.shape[0]
    NumCols = IPCoordsS.shape[1]
     #Find MinY And MaxY
    MinY = IPCoordsS[0,1]
    MaxY = IPCoordsS[-1, 1]

     #Count number of levels
    NumLev = 1
    NumBase = 0
    for i in range(1, NumRows):
        if NumLev == 1: NumBase = NumBase + 1
        if IPCoordsS[i, 1] - IPCoordsS[i - 1, 1] > Tol: NumLev = NumLev + 1

    NumTrap = NumLev - 1
    OutTrap  = np.zeros((NumTrap * 2, ipcols + 2))
     # write layer Y values to outtrap
    k = 0
    OutTrap[0, 0] = IPCoordsS[0, 1]
    for i in range(1, NumRows):
        if IPCoordsS[i, 1] - IPCoordsS[i - 1, 1] > Tol:
            k = k + 2
            if k >= NumTrap * 2: 
                break
            else:
                OutTrap[k, 0] = IPCoordsS[i, 1]
                OutTrap[k - 1, 0] = IPCoordsS[i, 1]

    OutTrap[k - 1, 0] = IPCoordsS[i, 1]
    
     # Add Bottom X vals
     # Form array of base node X values
    BaseX = np.zeros((NumBase, 2))
    BaseX[:, 0] = IPCoordsS[0:NumBase, 0]
    BaseX[:, 1] = IPCoordsS[0:NumBase, NumCols-1]
    
    if NumBase > 1: BaseX = BaseX[BaseX[:,0].argsort()]

     # check for apex and/or multiple horizontal lines at base
    i = 0
    k = 2
    while i < NumBase:
        OutTrap[0, k] = BaseX[i, 0]
        if i < NumBase-1:
            NDif = abs(BaseX[i + 1, 1] - BaseX[i, 1])
            if NDif == 1 or NDif == NumRows - 1:
                OutTrap[0, k + 1] = BaseX[i + 1, 0]
                i = i + 2
            else:
                OutTrap[0, k + 1] = BaseX[i, 0]
                i = i + 1
        else:
            OutTrap[0, k + 1] = BaseX[i, 0]
            i = i + 1
        k = k + 2

    OutTrap[0, 1] = k - 3
    while IPCoordsS[i, 1] - IPCoordsS[i - 1, 1] <= Tol:
        OutTrap[0, k] = IPCoordsS[i, 0]
        if k % 2 != 0:
            indx = IPCoordsS[i, NumCols-1]
            if indx < NumRows:
                if Coords[indx, 1] - Coords[indx-1, 1] > Tol:
                    OutTrap[0, k + 1] = IPCoordsS[i, 0]
                    k = k + 2
        else:
            k = k + 1
        i = i + 1
    
     # Add IP X values for each level
    for i in range(1, NumTrap * 2,  2):
        k = 2
        m = 2
        j = 0
        RowY = OutTrap[i, 0]
         # check for IP at node1
        while j < NumRows:
            if j == 0:
                jp = NumRows-1
                jn = 1
            elif j == NumRows-1:
                jp = j - 1
                jn = 0
            else:
                jp = j - 1
                jn = j + 1
            XDif = Coords[jn, 0] - Coords[j, 0]
            YDif = Coords[jn, 1] - Coords[j, 1]
            if abs(RowY - Coords[j, 1]) <= Tol:

                 #check for apex or flat

                if i < NumTrap * 2 - 1:
                    YDifP = Coords[j, 1] - Coords[jp, 1]
                    if abs(YDif) < Tol:
                        if jn == NumRows-1:
                            YDifN = Coords[0, 1] - Coords[jn, 1]
                        else:
                            YDifN = Coords[jn + 1, 1] - Coords[jn, 1]
                        
                        if XDif > 0:
                            if YDifP > 0:
                                OutTrap[i, k] = Coords[j, 0]
                                k = k + 1
                            else:
                                OutTrap[i + 1, m] = Coords[j, 0]
                                m = m + 1
                    
                            if YDifN > 0:
                                OutTrap[i + 1, m] = Coords[jn, 0]
                                m = m + 1
                            else:
                                OutTrap[i, k] = Coords[jn, 0]
                                k = k + 1
                            j = j + 1

                        else:
                            if YDifP > 0:
                                OutTrap[i, k] = Coords[j, 0]
                                k = k + 1
                            else:
                                OutTrap[i + 1, m] = Coords[j, 0]
                                m = m + 1
                            
                            if YDifN < 0:
                                OutTrap[i, k] = Coords[jn, 0]
                                k = k + 1
                            else:
                                OutTrap[i + 1, m] = Coords[jn, 0]
                                m = m + 1
                            j = j + 1
                    elif abs(YDifP) > 0:
                        if YDifP / YDif > 0:
                            OutTrap[i, k] = Coords[j, 0]
                            k = k + 1
                            OutTrap[i + 1, m] = Coords[j, 0]
                            m = m + 1
                        elif YDif > 0:
                            OutTrap[i + 1, m] = Coords[j, 0]
                            m = m + 1
                            OutTrap[i + 1, m] = Coords[j, 0]
                            m = m + 1
                        else:
                            OutTrap[i, k] = Coords[j, 0]
                            k = k + 1
                            OutTrap[i, k] = Coords[j, 0]
                            k = k + 1
                else:
                    OutTrap[i, k] = Coords[j, 0]
                    k = k + 1
                    if abs(YDif) < Tol:
                        OutTrap[i, k] = Coords[jn, 0]
                    else:
                        OutTrap[i, k] = Coords[j, 0]
                    k = k + 1
                    j = j + 1
            else:
                 # Find X for IP
                if (Coords[jn, 1] - RowY) / (RowY - Coords[j, 1]) > Tol:
                    OutTrap[i, k] = Coords[j, 0] + XDif * ((RowY - Coords[j, 1]) / YDif)
                    if i < NumTrap * 2-1: OutTrap[i + 1, m] = OutTrap[i, k]
                    k = k + 1
                    m = m + 1
            j = j + 1

        OutTrap[i, 1] = k - 3
        if k > 4: 
            xvals = OutTrap[i, 2:k]
            xvals = np.sort(xvals)
            OutTrap[i, 2:k] = xvals
        if i < NumTrap * 2-1: 
            if m > 4:
                xvals = OutTrap[i+1, 2:m]
                xvals = np.sort(xvals)
                OutTrap[i+1, 2:m] = xvals
            OutTrap[i + 1, 1] = m - 3
    OutTrap = py_sortt(OutTrap, [0, 2])
    for i in range(0, OutTrap.shape[0]):
        if OutTrap[i, 3] < OutTrap[i, 2]:
            temp = OutTrap[i, 2]
            OutTrap[i, 2] = OutTrap[i, 3]
            OutTrap[i, 3] = temp
    return OutTrap



def SecPropH(CoordA, Out = 1, InTrap = False):
#  # Find section properties of a shape defined by node coordiantes, by dividing into trapeziums parallel to the X axis, or directly from trapezium list
# Dim HTrapA As Variant, H As Double, SPropA(1 To 14, 1 To 1), b As Double, c As Double, d As Double, D2 As Double
# Dim XB As Double, YB As Double, XC As Double, YC As Double, AX As Double, AY As Double, IX As Double, IY As Double, IXY As Double
# Dim Xbar As Double, Ybar As Double, IXC As Double, IYC As Double, IXYC As Double, IXYO As Double, IXYORel As Double, a As Double
# Dim IU As Double, IV As Double, Theta As Double, IXYCRel As Double
# Dim NumRows As Long, i As Long, j As Long, k As Long, Area As Double, NumSeg As Long
    Tol = 0.0000000001

    SPropA = np.zeros(14)
    if InTrap == False:
        HTrapA = HIP_2(CoordA)
    else:
        HTrapA = CoordA
    #return HTrapA
    NumRows = HTrapA.shape[0]

    for i in range(1, NumRows, 2):
        YB = HTrapA[i - 1, 0]
        H = HTrapA[i, 0] - YB

        if abs(H) > Tol:
            NumSeg = int(HTrapA[i, 1]) + 1
            for j in range(2, NumSeg+1, 2):
                XB = HTrapA[i - 1, j]
                c = (HTrapA[i, j + 1] - HTrapA[i, j])
                b = (HTrapA[i - 1, j + 1] - XB)
                if abs(b + c) > Tol:
                    d = HTrapA[i - 1, j + 1] - HTrapA[i, j + 1]
                    D2 = HTrapA[i, j] - XB
                    Area = H / 2 * (b + c)
                    XC = (2 * b  ** 2 + 2 * b * c - b * d - 2 * c * d - c  ** 2) / (3 * (c + b)) + XB
                    YC = ((2 * c + b) / (c + b)) * H / 3 + YB
                    IX = H  ** 3 * (3 * c + b) / 12
                    IY = H * ((b - d)  ** 3 / 3 - (D2)  ** 3 / 12 + d  ** 3 / 36 + d / 2 * (b - d * 2 / 3)  ** 2)
                    IXY = ((b - d)  ** 2 / 4 - ((D2)  ** 2 + d  ** 2) / 72 - (D2  ** 2 * 2 - d * (3 * b - 2 * d)) / 18) * H  ** 2
                    SPropA[0] = SPropA[0] + Area
                    SPropA[1] = SPropA[1] + Area * (YC)
                    SPropA[2] = SPropA[2] + Area * (XC)
                    SPropA[3] = SPropA[3] + IX + Area * ((YC)  ** 2 - (YC - YB)  ** 2)
                    SPropA[4] = SPropA[4] + IY + Area * ((XC)  ** 2 - (XC - XB)  ** 2)
                    SPropA[5] = SPropA[5] + IXY + Area * (XC * YC - (YC - YB) * (XC - XB))
               
    Area = SPropA[0]
    Xbar = SPropA[2] / Area
    Ybar = SPropA[1] / Area
    IXYO = SPropA[5]
    IXC = SPropA[3] - Area * Ybar  ** 2
    IYC = SPropA[4] - Area * Xbar  ** 2
    IXYC = IXYO - Area * Xbar * Ybar

    if IXC > IYC: 
        IXYORel = IXYO / IXC 
    else: 
        IXYORel = IXYO / IYC
    if abs(IXYORel) < Tol: IXYO = 0

    a = ((IXC - IYC) * (IXC - IYC) / 4 + IXYC  ** 2)  ** 0.5
    IU = (IXC + IYC) / 2 + a
    IV = (IXC + IYC) / 2 - a
    if IXC > IYC: 
        IXYCRel = IXYC / IXC 
    else: 
        IXYCRel = IXYC / IYC
    
    if abs(IXYCRel) > Tol:
        Theta = 0.5 * (atan2(2 * IXYC, (IXC - IYC)))
    else:
        IXYC = 0
        Theta = 0

    Theta = Theta * 180 /  pi

    SPropA[6] = Xbar
    SPropA[7] = Ybar
    SPropA[8] = IXC
    SPropA[9] = IYC
    SPropA[10] = IXYC
    SPropA[11] = IU
    SPropA[12] = IV
    SPropA[13] = Theta

    return SPropA


# Sub PlotTrap()
#  # Plot trapezoidal shapes defined in HIP_2 format

# Dim TrapRange As Range, TrapOut As Range
# Dim NumRows As Long, NumCols As Long, OutDat() As Variant, OutRows As Long, NumTrap As Long
# Dim X11 As Double, X12 As Double, Y1 As Double
# Dim X21 As Double, X22 As Double, Y2 As Double
# Dim i As Long, j As Long, k As Long

#     Set TrapRange = Range("TrapRange")
#     NumRows = TrapRange.Rows.Count
#     NumCols = TrapRange.Columns.Count

#     for i = 1 To NumRows Step 2
#         On Error GoTo endcount
#         NumTrap = NumTrap + TrapRange(i, 2) / 2
#     Next i
# endcount:
#     NumRows = i - 1
#     ReDim OutDat(1 To NumTrap * 6, 1 To 2)

#     j = 1
#     k = 3
#     for i = 1 To NumRows Step 2
#         Do While k < TrapRange(i, 2) + 2
#             Y1 = TrapRange(i, 1)
#             Y2 = TrapRange(i + 1, 1)
#             X11 = TrapRange(i, k)
#             X12 = TrapRange(i, k + 1)
#             X21 = TrapRange(i + 1, k)
#             X22 = TrapRange(i + 1, k + 1)
#             OutDat(j, 1) = X11
#             OutDat(j, 2) = Y1
#             OutDat(j + 1, 1) = X21
#             OutDat(j + 1, 2) = Y2
#             OutDat(j + 2, 1) = X22
#             OutDat(j + 2, 2) = Y2
#             OutDat(j + 3, 1) = X12
#             OutDat(j + 3, 2) = Y1
#             OutDat(j + 4, 1) = X11
#             OutDat(j + 4, 2) = Y1
#             OutDat(j + 5, 1) = 0     #X21
#             OutDat(j + 5, 2) = 0     #Y2
#             j = j + 6
#             k = k + 2
#         Loop
#         k = 3
#     Next i
#     Set TrapOut = Range("trapout")
#     With TrapOut
#         .ClearContents
#         .Resize(j - 1, 2).Name = "TrapOut"
#     End With
#     for i = 1 To j - 6 Step 6
#         for j = 0 To 4
#             TrapOut(i + j, 1) = OutDat(i + j, 1)
#             TrapOut(i + j, 2) = OutDat(i + j, 2)
#         Next j
#     Next i
# End Sub



# Function Trim2SB(TrapList As Variant, SBDepth As Double)
# Dim NumRows As Long, Baseoff As Long, TopY As Double, TrapOut() As Variant, Maxsegs As Long, i As Long, j As Long, KW As Double, k As Long

#     if TypeName(TrapList) = "Range": TrapList = TrapList.Value2
#     NumRows = UBound(TrapList)

#     Maxsegs = 6
#     TopY = TrapList(NumRows, 1)
#     for i = NumRows - 1 To 1 Step -2
#         if TrapList(i, 2) > Maxsegs: Maxsegs = TrapList(i, 2)
#         if TopY - TrapList(i, 1) > SBDepth: Exit for
#     Next i

#     if i < 1:
#         Trim2SB = TrapList
#         Exit Function
#     End if

#     Baseoff = i
#     ReDim TrapOut(1 To NumRows - Baseoff + 1, 1 To Maxsegs + 2)
#     k = NumRows - Baseoff
#     for i = NumRows - 1 To Baseoff + 2 Step -2
#         TrapOut(k + 1, 1) = TrapList(i + 1, 1)
#         TrapOut(k, 1) = TrapList(i, 1)
#         TrapOut(k + 1, 2) = TrapList(i + 1, 2)
#         TrapOut(k, 2) = TrapList(i, 2)
#         for j = 3 To TrapList(i, 2) + 2
#             TrapOut(k + 1, j) = TrapList(i + 1, j)
#             TrapOut(k, j) = TrapList(i, j)
#         Next j
#         k = k - 2
#     Next i

#     TrapOut(2, 1) = TrapList(i + 1, 1)
#     TrapOut(2, 2) = TrapList(i + 1, 2)

#     for j = 3 To TrapList(i, 2) + 2
#         TrapOut(2, j) = TrapList(i + 1, j)
#         TrapOut(1, j) = TrapList(i, j)
#     Next j
#     TrapOut(1, 2) = TrapList(i, 2)
#     TrapOut(1, 1) = TopY - SBDepth
#     KW = (TrapList(i + 1, 1) - TrapOut(1, 1)) / (TrapList(i + 1, 1) - TrapList(i, 1))
#     for j = 3 To TrapList(i, 2) + 2
#         TrapOut(1, j) = TrapList(i + 1, j) + (TrapList(i, j) - TrapList(i + 1, j)) * KW
#     Next j
#     Trim2SB = TrapOut

# End Function

@xl_func
@xl_arg('SectXY', 'numpy_array')
def Trim2SBXY(SectXY, YNA, NAang, AngUnit = "R", Out = 0):
# ' Trim section specified by coordinates to NA at given Y and angle
# Dim Numrows As Long, NumSegs As Long, Baseoff As Long, i As Long, j As Long, k As Long, IPA As Variant, MaxY As Double, IProw As Long
# Dim NAA(1 To 2, 1 To 2) As Double, DX As Double, DY As Double, ResXY() As Double, Nod1 As Long, Nod2 As Long, Yoff As Double, OutXY() As Double
# Dim FirstNAEnd2 As Long, NumIPRows As Long
    NALen = 20000.
    NAA = np.zeros((2, 2))
    if AngUnit.upper() != "R" : NAang = NAang * pi / 180
    DX = NALen * cos(NAang)
    DY = NALen * sin(NAang)
    
    NAA[0,0] = -DX
    NAA[0,1] = YNA - DY
    NAA[1,0] = DX
    NAA[1,1] = YNA + DY
    
    if Out == 2:
        return NAA
    
    IPA = IP(SectXY, NAA)
    if Out == 1:
        return IPA
        
    Numrows = SectXY.shape[0]
    NumIPRows = IPA.shape[0]
    if Numrows < 2 :
        return SectXY
        
#     ' Count number of output segments and find max Y
    MaxY = YNA
    FirstNAEnd2 = 2
    NumSegs = 0
    if SectXY[0,1] > YNA + SectXY[0,0] * tan(NAang):
        for i in range(0, int(IPA[0, 2])):
            if SectXY[i, 1] > MaxY : MaxY = SectXY[i,1]
        
        NumSegs = IPA[0,2] + 2
        FirstNAEnd2 = 1

    # for i in range(FirstNAEnd2, NumIPRows, 2):
    for i in range(0, NumIPRows, 2):
        if IPA[i, 1] > MaxY: MaxY = IPA[i, 1]
        NumSegs = NumSegs + IPA[i, 2] - IPA[i - 1, 2] + 1
        if Numrows > i : NumSegs += 1

    ResXY = np.zeros((Numrows + 3, 2))
    # ' Find first node above NA
    for i in range(0, Numrows):
        Yoff = SectXY[i,1] - ((SectXY[i,0] - NAA[0,0]) * tan(NAang) + NAA[0,1])
        if Yoff >= 0 : break
    
    j = 0
    IProw = FirstNAEnd2 - 1
    if i == 0 :
    #  Add last IP row as node 1
        ResXY[j,0] = IPA[NumIPRows-1, 0]
        ResXY[j, 1] = IPA[NumIPRows-1, 1]
        j = 1

    if i <= IPA[0,2] :
        Nod1 = 1
        Nod2 = int(IPA[0,2])
    else:
        ResXY[0,0] = IPA[0,0]
        ResXY[0,1] = IPA[0,1]
        Nod1 = int(IPA[0,2]) + 1
        if NumIPRows > 1 : Nod2 = int(IPA[1,2])
        j = 1
    
    for i in range(IProw, IPA.shape[0], 2):
        for k in range(Nod1, Nod2+1):
            ResXY[j, 0] = SectXY[k, 0]
            ResXY[j, 1] = SectXY[k, 1]
            j += 1
        
        if IPA.shape[0] >= i+1:
            ResXY[j,0] = IPA[i,0]
            ResXY[j, 1] = IPA[i,1]
            j +=  1
            if IPA.shape[0] >= i + 2 :
                ResXY[j,0] = IPA[i + 1, 0]
                ResXY[j, 1] = IPA[i + 1, 1]
                Nod1 = int(IPA[i + 1, 2]) + 1
                if IPA.shape[0] >= i + 3 :
                    Nod2 = int(IPA[i + 2, 2])
                else:
                    Nod2 = Numrows
            j += 1
        
    # j -= 1
    # ResXY[j+1,0] = IPA[0,0]
    # ResXY[j+1,1] = IPA[0,1]
    if Out == 3: return ResXY
    if j < ResXY.shape[0]:
        OutXY = np.zeros((j, 2))
        for i in range(0, j):
            OutXY[i,:] = ResXY[i,:]
        OutXY[-1,:] = OutXY[0,:]
        return OutXY
    else:
        return ResXY

@xl_func
@xl_arg('SectXY', 'numpy_array')
def Trim2SBXY2(SectXY, YNA, NAang, AngUnit = "R", Out = 0):
# ' Trim section specified by coordinates to NA at given Y and angle

    NALen = 20000.
    NAA = np.zeros((2, 2))
    if AngUnit.upper() != "R" : NAang = NAang * pi / 180
    DX = NALen * cos(NAang)
    DY = NALen * sin(NAang)
    
    NAA[0,0] = -DX
    NAA[0,1] = YNA - DY
    NAA[1,0] = DX
    NAA[1,1] = YNA + DY
    
    if Out == 2:
        return NAA
    
    IPA = IP(SectXY, NAA)
    if Out == 1:
        return IPA
        
    Numrows = SectXY.shape[0]
    try:
        NumIProws = IPA.shape[0]
    except:
        NumIProws = 0
    if NumIProws < 2 :
        return SectXY
    
    NAoff = np.zeros((Numrows, 3))
    NAoff[:,0] = SectXY[:,0]
    NAoff[:,1] = YNA
    if NAang !=0:
        NAoff[:,1] += NAoff[:,0]*tan(NAang)
    NAoff[:,2] =SectXY[:,1]
    NAoff[:,2] -= NAoff[:,1]
    if Out == 3: return NAoff
    Trimrows = Numrows + NumIProws
    RtnA = np.zeros((Trimrows, 2))
    i = 0
    j = 0
    k = 0
    while i<Numrows and j<=NumIProws:
        if j == NumIProws:
            if NAoff[i,2] >= 0:
                RtnA[k,:] = SectXY[i,0:2]
                k+= 1
            i+= 1
        elif i <= IPA[j,2]:
            if NAoff[i,2] >= 0:
                RtnA[k,:] = SectXY[i,0:2]
                k+= 1
            i+= 1
        else:
            RtnA[k,:] = IPA[j,0:2]
            j+= 1
            k+= 1
    if RtnA[k-1,:].any != RtnA[0,:].any:
        RtnA[k, :] = RtnA[0,:]
    return RtnA[0:k+1,:]

@xl_func
@xl_arg('Line1', 'numpy_array')
@xl_arg('Line2', 'numpy_array')
def IP(Line1, Line2, xy =0, ipno =-1):
    Tol = 0.00000000001
    Line1Rows = Line1.shape[0]
    Line2Rows = Line2.shape[0]

    X11 = np.zeros(Line1Rows)
    X12 = np.zeros(Line1Rows)
    X21 = np.zeros(Line2Rows)
    X22 = np.zeros(Line2Rows)
    Y11 = np.zeros(Line1Rows)
    Y12 = np.zeros(Line1Rows)
    Y21 = np.zeros(Line2Rows)
    Y22 = np.zeros(Line2Rows)

    C1 = np.zeros(Line1Rows)
    C2 = np.zeros(Line2Rows)
    Slope1 = np.zeros(Line1Rows)
    Slope2 = np.zeros(Line2Rows)
    XD1 = np.zeros(Line1Rows)
    XD2 = np.zeros(Line2Rows)
    YD1 = np.zeros(Line1Rows)
    YD2 = np.zeros(Line2Rows)

    if Line2Rows > 1 :
        maxrows = (Line1Rows - 1) * (Line2Rows - 1)
    else:
        maxrows = (Line1Rows - 1)
    IPA = np.zeros((maxrows, 5))

#     'Iterate index from 1 to 1 less than number of rows
# ' Line 1
    for n in range(0, Line1Rows - 1):
        X11[n] = Line1[n, 0]
        X12[n] = Line1[(n + 1), 0]
        Y11[n] = Line1[n, 1]
        Y12[n] = Line1[(n + 1), 1]
        XD1[n] = X12[n] - X11[n]
        YD1[n] = Y12[n] - Y11[n]
        if YD1[n] != 0 :
            if abs(XD1[n] / YD1[n]) < Tol :
                XD1[n] = 0
            elif abs(YD1[n] / XD1[n]) < Tol :
                YD1[n] = 0

#     ' Check for single cell Line2

    if Line2Rows == 1 :
        return IPax(Line1, Line2, xy)

# 'Line 2
    for n in range(0, Line2Rows - 1):
        X21[n] = Line2[n, 0]
        X22[n] = Line2[n + 1, 0]
        Y21[n] = Line2[n, 1]
        Y22[n] = Line2[n + 1, 1]
        XD2[n] = X22[n] - X21[n]
        YD2[n] = Y22[n] - Y21[n]
        if YD2[n] != 0 :
            if abs(XD2[n] / YD2[n]) < Tol :
                XD2[n] = 0
            elif abs(YD2[n] / XD2[n]) < Tol :
                YD2[n] = 0

# ' Find IP for each line
    k = 0
    for i in range(0, Line1Rows - 1):
        for j in range(0, Line2Rows - 1):
            IPRes = IPvect(X11[i], Y11[i], X21[j], Y21[j], XD1[i], YD1[i], XD2[j], YD2[j])
            if IPRes[2] == 1 and IPRes[3] == 0 and i > 0 :
                # ' Check if line 2 crosses line 1 or passes through vertex
                Slope1[i - 1] = atan2(YD1[i - 1], XD1[i - 1])
                Slope1[i] = atan2(YD1[i], XD1[i])
                Slope2[j] = atan2(YD2[j], XD2[j])
                if (Slope2[j] < Slope1[i - 1] and Slope2[j] > Slope1[i]) or (Slope2[j] > Slope1[i - 1] and Slope2[j] < Slope1[i]) : IPRes[2] = 0
            
            if IPRes[2] == 1 :
                IPA[k, 0] = IPRes[0]
                IPA[k, 1] = IPRes[1]
                IPA[k, 2] = i
                IPA[k, 3] = j
                IPA[k, 4] = IPRes[3]
                k += 1

    if k == 0 :
        return 'No IP'
    elif ipno >= 0 :
        if xy > 0 : 
            IP = IPA[ipno, xy] 
        else: 
            IP = np.array([IPA[ipno, 0], IPA[ipno, 1]])
    else:
        if (k) < maxrows :
            IPA2 = np.zeros((k, 5))
            IPA2[:, :] = IPA[0:k, 0:5]
            return IPA2
        else:
            return IPA

def IPax(Line1, Line2, xy, ipno = -1):
# Dim Line1Rows As Long
# Dim X21 As Double, Y21 As Double, X22 As Double, Y22 As Double
# Dim IPX As Double, IPY As Double, IPA() As Double, X1min As Double, X1max As Double
# Dim Y1min As Double, Y1max As Double
# Dim i As Long, k As Long, n As Long
    MinDiff = 0.00000000000001
    Line1Rows = Line1.shape[0]
    X11 = np.zeros(Line1Rows)
    X12 = np.zeros(Line1Rows)
    Y11 = np.zeros(Line1Rows)
    Y12 = np.zeros(Line1Rows)
    
    C1 = np.zeros(Line1Rows)
    Slope1 = np.zeros(Line1Rows)
    XD1 = np.zeros(Line1Rows)
    YD1 = np.zeros(Line1Rows)
    
    IPA = np.zeros((Line1Rows, 4))
    
#     ' Read line 1 data
#     'Iterate index from 0 to 2 less than number of rows
    LastLine = Line1Rows-1
    X11[0:LastLine] = Line1[0:LastLine, 0]
    X12[0:LastLine] = Line1[1:Line1Rows, 0]
    Y11[0:LastLine] = Line1[0:LastLine, 1]
    Y12[0:LastLine] = Line1[1:Line1Rows, 1]
    XD1[0:LastLine] = X12[0:LastLine] - X11[0:LastLine]
    YD1[0:LastLine] = Y12[0:LastLine] - Y11[0:LastLine]
    for n in range(0, LastLine):
        if abs(XD1[n]) > MinDiff :
            Slope1[n] = YD1[n] / XD1[n]
            C1[n] = Y11[n] - X11[n] * Slope1[n]

    if xy == 1 :
        Y21 = Line2[0,1]
        Y22 = Y21
        X21 = -1E+99
        X22 = 1E+99
    else:
        Y21 = -1E+99
        Y22 = 1E+99
        X21 = Line2[0,0]
        X22 = X21

    k = 0
    for i in range(0, LastLine):
        if abs(XD1[i]) <= MinDiff and xy == 1 :
            IPX = X11[i]
            IPY = Y21

            Y1min = Y11[i]
            Y1max = Y12[i]
            if Y12[i] < Y11[i]:
                Y1min = Y12[i]
                Y1max = Y11[i]

            if IPY >= Y1min and (Y1max - IPY) > MinDiff:
                IPA[k, 0] = IPX
                IPA[k, 1] = IPY
                k += 1


        elif (abs(XD1[i]) > MinDiff and xy == 2) or xy == 1 :
            if xy == 1 and Slope1[i] != 0:
                IPY = Y21
                IPX = X11[i] + (IPY - Y11[i]) / Slope1[i]
            elif xy == 2:
                IPX = X21
                IPY = Y11[i] + (IPX - X11[i]) * Slope1[i]
            
            X1min = X11[i]
            X1max = X12[i]
            if X12[i] < X11[i]:
                X1min = X12[i]
                X1max = X11[i]

            if IPX >= X1min and (X1max - IPX) > MinDiff :
                IPA[k,0] = IPX
                IPA[k,1] = IPY
                IPA[k,2] = X1max - IPX
                k += 1
        
    if ipno > 0 : 
        return IPA[ipno, 2 - xy] 
    else: 
        return IPA

def IPvect(X11, Y11, X21, Y21, dX1, dY1, dX2, dY2):
# Dim s As Double, t As Double, Denom As Double, N1 As Double, N2 As Double, ResA(1 To 4) As Variant
    ResA = np.zeros(4)
    Denom = -dX2 * dY1 + dX1 * dY2
    if Denom == 0:
        ResA[2] = 0
        return ResA
    
    N1 = (-dY1 * (X11 - X21) + dX1 * (Y11 - Y21))
    N2 = (dX2 * (Y11 - Y21) - dY2 * (X11 - X21))
    s = N1 / Denom
    t = N2 / Denom
    
# '    If t = 0 Then
# '        t = RelTol
# '    ElseIf t = 1 Then
# '        t = 1 - RelTol
# '    End If
    if (s < 0 or s >= 1) or (t < 0 or t >= 1):
        ResA[2] = 0
        return ResA
        
    ResA[2] = 1
    ResA[3] = t
    
    ResA[0] = X11 + t * dX1
    ResA[1] = Y11 + t * dY1
    return ResA

