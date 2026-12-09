#-------------------------------------------------------------------------------
# Name:         RC design
# Purpose:      Reinforced concrete design functions for Excel
#
# Author:      Doug Jenkins
#
# Created:     04/12/2026
# Copyright:   (c) Interactive Design Services Pty Ltd 2019-2026
# Licence:     
#-------------------------------------------------------------------------------

import code
import copy
from unittest import case
import numpy  as np
import numpy.polynomial.polynomial as poly
from math import log, exp, sin, cos, tan, atan2  #, pi
from pyScipy3 import  py_CubicSpline, get_kwargs_int_range, py_QuadS

try:
    from py_Units4Excel import py_ToSIBase, py_FromSIBase
except:
    pass
from py_CoordGeom import SecProp, Rotate, RotateC, HIP_2, SecPropH

import win32com.client
import win32api


from pyxll import xl_func, xl_arg, xl_return, xl_app, xl_macro
from pyxll import xl_menu, get_active_object
import scipy.optimize as sopt
from scipy.integrate import quad
from pyNumpy import py_sorti, py_sortt


# import time

XTol = 0.0000000001
Minaxld = 0.1
ASPhit1 = 0.85
ASPhit2 = 0.8
ASPhic = 0.6
ASEpscu = 0.003

ECPhit = 1. 
ECPhic = 1.
ACIPhit = 0.9
ACIPhic = 0.65
ACIEpscu = 0.003
XTol = 0.0000000001
SigC = 0.0

@xl_func
@xl_arg('InCells', 'numpy_column<var>')
@xl_arg('Puin', 'numpy_column')
@xl_arg('Offs1', 'int')
@xl_arg('Offs2', 'int')
@xl_arg('Muin', 'numpy_column')
@xl_arg('SectionA', 'numpy_array', ndim = 2)
@xl_arg('ShearReo', 'numpy_column<var>')
@xl_arg('Code', 'int')
@xl_arg('VTuin', 'numpy_array', ndim = 2)
@xl_arg('PreStressA', 'numpy_column<var>')
@xl_return('object')  # 'numpy_array<var>')
def py_UmomC(InCells, Puin, Muin = [], SectionA = [], ShearReo = [], Code = 1, VTuin = [], PreStressA = []):
    Offs1 = 0
    Offs2 = 0
    return py_Umom(InCells, Puin, Offs1, Offs2, Muin, SectionA, ShearReo, Code, VTuin, PreStressA)


@xl_func
@xl_arg('InCells', 'numpy_column<var>')
@xl_arg('Puin', 'numpy_column')
@xl_arg('Offs1', 'int')
@xl_arg('Offs2', 'int')
@xl_arg('Muin', 'numpy_column')
@xl_arg('SectionA', 'numpy_array', ndim = 2)
@xl_arg('ShearReo', 'numpy_column<var>')
@xl_arg('CodeA', 'numpy_row')
@xl_arg('CodeVer', 'int')
@xl_arg('VTuin', 'numpy_array', ndim = 2)
@xl_arg('PreStressA', 'numpy_column<var>')
@xl_return('numpy_array<var>')
def py_Umom(InCells, Puin, Offs1, Offs2 = 0, Muin = [], SectionA = [], ShearReo = [], CodeA = [], VTuin = [], PreStressA = []):
    NumP = Puin.shape[0]    
    if Offs1 == 0:
        outcols = 12
    else:        
        outcols = 1
    Umoma = np.empty((29, outcols), dtype = object)  
    if Offs1 == 0: UmomaC = np.empty((29, outcols, NumP), dtype = object)

    if type(CodeA) == np.ndarray:
        Code = CodeA[0]
        CodeVer = CodeA[1] if len(CodeA) > 1 else 1
        if CodeVer < 1: CodeVer = 1
    else:
        Code = 1
        CodeVer = 1

    if InCells.shape[0] < 12:
        return np.array(["Input range too small"])
    
    if Code in (6, 11, 12, 13):  # > 10 and Code < 14:
        return np.array(["Invalid code"])
        
    elif Code == 4 or Code == 5 or Code == 3:
        return np.array(["Use UMomP for this code"])


    W = InCells[0]
    if type(SectionA) == np.ndarray:
        D = SectionA[0,0]
    else:
        D = InCells[1]
    
    
    Diat = InCells[2]
    Numt = InCells[3]
    Covt = InCells[4]
    Diab = InCells[5]
    Numb = InCells[6]
    Covb = InCells[7]
    Fc = InCells[8]
    Fys = InCells[9]
    Es = InCells[10]
    RClass = InCells[11].upper()
    SBtype = InCells[12]
    # if Code = ACI:
    #     if RClass != "S": RClass = "R"
    #else:
    #     if RClass != "L": RClass = "N"
    # End if
    if InCells.shape[0] > 13: 
        QoG = InCells[13] 
    else: 
        QoG = 0.

    CheckShear = False
    if Code < 3:
        if isinstance(ShearReo, np.ndarray) and isinstance(VTuin, np.ndarray):
            if Offs1 == 0 or Offs1 >= 11 : CheckShear = True

    #' Calc reinforcement levels, area and yield strain

    Dp = 0.
    Sign = 0
    Dtop = Covt + Diat / 2
    Astop = Numt * (Diat / 2) ** 2 * np.pi
    Astop1 = Astop
    dt = Dtop
    Ast = Astop
    DBot = D - Covb - Diab / 2
    Asbot = Numb * (Diab / 2) ** 2 * np.pi
    Asbot1 = Asbot
    db = DBot
    Asb = Asbot
    Eys = Fys / Es

    SBFA = np.zeros(8)
    Epscu, Alpha1, R, G, n = Parabfact(Code, Fc, SBFA, CodeVer = CodeVer)
    # if Offs1 == 7: return np.array([Epscu, Alpha1, R, G, n, Code, CodeVer])
    FcR = Fc * R
    DcFact = SBFA[6]

#     ' Read axial load data and moment data if present, and dimension moment output array
    NumOut = NumP
    UmomOut = np.zeros((NumOut,1))

    if len(Muin) == 0:
        NumM = 0
        Mstar = 0.
    else:
        NumM = Muin.shape[0]
        Mstar = Muin[0]
    
    Mu = 0
    for i in range(NumP):
        e0 = Epscu
        
        Pu = Puin[i] * 1000.

        if NumM > i:
            Mstar = Muin[i]
        # elif Mstar == 0:
        #     if InCells[6] == 0:
        #         Mstar = -1000000000.
        #     else:
        #         Mstar = 1000000000.
        
        
        if type(VTuin) == np.ndarray:
            if VTuin.shape[0] >= i+1: 
                Vu = VTuin[i, 0] * 1000.
                try:
                    Tu = VTuin[i, 1] * 1000000.
                except:
                    Tu = 0.
        else:
            Vu = 0.
            Tu = 0.
        
        Astop = Astop1
        Asbot = Asbot1
        if type(SectionA) == np.ndarray:
            Secti = SectionA[i, :]
            if Secti[0] > 0: D = Secti[0]
            if SectionA.shape[1] > 1:
                if Secti[1] > 0: Astop = Secti[1]
            if SectionA.shape[1] > 2:
                if Secti[2] > 0: Asbot = Secti[2]
        else:
            Secti = np.zeros(1)
        if D != Dp:    # update maximum loads if D has changed
            DBot = D - Covb - Diab / 2
            
            # find max tension and compression loads
            # Max tension
            Nu0t = -Fys * (Ast + Asb)
            Mu0t = -Fys * (Ast * (D / 2 - dt) + Asb * (D / 2 - db))
    

            # Yield in compression of bottom steel = max compression load
            if Eys < e0: 
                namax = db * e0 / (e0 - Eys) 
            else:
                namax = 1000000.
            Nu0c = D * W * Alpha1 * Fc + (Fys - Alpha1 * Fc) * (Ast + Asb)
            Mu0c = (Ast * (D / 2 - dt) + Asb * (D / 2 - db)) * (Fys - Alpha1 * Fc)

        if Code == 1:
            Phitens = 0.85
            PhiComp = 0.6
            if QoG >= 0.25: PhiComp = 0.65
        elif Code == 7:
            Phitens = 0.9
            if RClass == "S":
                PhiComp1 = 0.75
                PhiCompMax = 0.75 * 0.85
            else:
                PhiComp1 = 0.65
                PhiCompMax = 0.65 * 0.8
        else:
            Phitens = 0.8
            PhiComp = 0.6

        # Exit if Pu is outside possible range
        if Code == 7: PhiComp = PhiCompMax
        if Pu < Nu0t * Phitens or Pu > Nu0c * PhiComp:
        #    if Offs1 < 9 or Offs1 > 10:
            return np.array(['Pu outside limits'])
        if Code == 7: PhiComp = PhiComp1

        # if tension face top, swap layers
        Signp = Sign
        Sign = 1
        if len(Muin) > 0:
            if Pu != 0: 
                EPu = Mstar * 1e6/ Pu 
            else: 
                EPu = Mstar * 1e6/ 1
            if Pu < 0:
                if EPu < Mu0t / Nu0t:
                    Sign = 1
                else:
                    Sign = -1
            elif Pu >= 0:
                if EPu >= Mu0c / Nu0c:
                    Sign = 1
                else:
                    Sign = -1

            if Pu == 0 and Mstar == 0: Sign = 1
        elif Mstar < 0:
            Sign = -1
        
        if Sign == 1:
            dt = Dtop
            db = DBot

            Ast = Astop
            Asb = Asbot
        else:
            dt = D - DBot
            db = D - Dtop

            Ast = Asbot
            Asb = Astop

            


#             ' if D or Sign has changed:
#             ' Find Nub, balance axial load, axial load for full compression block,
#             ' and NA depth for full compression and tension
#             ' For ACI find tension control and compression control limits

        if D != Dp or Sign != Signp:
            # Balance load
            if Code != 7:
                e0b = 0.003  # e0 for calculation of Nub
                Kub = e0b / (e0b + Eys)
                DNAb = db * Kub
                Pcb = (R * DNAb * G * W) * Fc
                if Escompb := e0 * (1 - dt / DNAb) > Fys/Es: Escompb = Fys/Es
                # if Escompb > Fys / Es: Escompb = Fys / Es
                Pscompb = (Escompb * Es) * Ast
                if DNAb * G > dt: Pscompb = Pscompb - FcR * Ast
                Estensb = -Fys / Es
                Pstensb = -Fys * Asb
                Nub = (Pcb + Pscompb + Pstensb)
                Mub = Pstensb * (D / 2 - db) + Pscompb * (D / 2 - dt) + Pcb * (D / 2 - (DNAb * G / 2))
            else:
                # Tension controlled load
                e0b = 0.003  # e0 for calculation of Nub
                Epsst = 0.005
                Kub = e0b / (e0b + Epsst)
                DNAt = db * Kub
                Pcb = (R * DNAt * G * W) * Fc
                Escompb = e0 * (1 - dt / DNAt)
                if Escompb > Fys / Es: Escompb = Fys / Es
                Pscompb = (Escompb * Es) * Ast
                if DNAt * G > dt: Pscompb = Pscompb - FcR * Ast
                Estensb = -Fys / Es
                Pstensb = -Fys * Asb
                Nut = (Pcb + Pscompb + Pstensb)

                # Compression controlled load
                Epsst = 0.002
                Kub = e0b / (e0b + Epsst)
                DNAb = db * Kub
                Pcb = (R * DNAb * G * W) * Fc
                Escompb = e0 * (1 - dt / DNAt)
                if Escompb > Fys / Es: Escompb = Fys / Es
                Pscompb = (Escompb * Es) * Ast
                if DNAb * G > dt: Pscompb = Pscompb - FcR * Ast
                Pstensb = (-Epsst * Es) * Asb
                Nuc = (Pcb + Pscompb + Pstensb)


            # NA at base of concrete section
            Xd = D  # / G
            Sigst = Es * e0 * (1 - dt / Xd)
            if Sigst > Fys: Sigst = Fys
            Sigst = Sigst - Fc * R
            Sigsb = Es * e0 * (1 - db / Xd)
            if Sigsb > Fys: Sigst = Fys
            Sigsb = Sigsb - Fc * R
            NuD = D * W * R * G * Fc + Sigst * Ast + Sigsb * Asb
            Mud = Ast * (D / 2 - dt) * Sigst + Asb * (D / 2 - db) * Sigsb + D * W * R * G * Fc * (D / 2 - (D * (1 - DcFact)))

            # Max NA depth
            namax = db * e0 / (e0 - Eys)

            #Depth NA for 0 axial load and Phi0
            Pu = 0
            XP = Asb * Fys / (Fc * R * G * W)
            # Check change in Mu
            # X, Pc, Pst, Psb, Pcalc, Muc, Must, Musb, Mu, Est, Esb, ecb, SigC, Sigst, Sigsb, Sigcb, LAc = FindNA1_1(Fc, Pu, Code, D, W, dt, db, Ast, Asb, XP, Es, Eys, G, Fys, R, e0, DcFact)
            X = FindNA1_1(Fc, Pu, Code, D, W, dt, db, Ast, Asb, XP, Es, Eys, G, Fys, R, e0, DcFact)[0]
            DNA0 = X
            ku0 = DNA0 / db
            Phi0 = 0.
            if Code == 14 or Code == 8:
                if ku0 <= 0.4:
                    Phi0 = 0.8
                else:
                    DNA0 = db * ku0
                    Pcb = (R * DNA0 * G * W) * Fc
                    Escompb = e0 * (1 - dt / DNA0)
                    if Escompb > Fys / Es: Escompb = Fys / Es
                    Pscompb = (Escompb * Es) * Ast
                    if DNA0 * G > dt: Pscompb = Pscompb - FcR * Ast
                    Mu0 = Pcb * (db - (DNA0 * G) / 2) + Pscompb * (db - dt)
                    Ku0eff = 0.4
                    DNA0 = db * Ku0eff
                    Pcb = (R * DNA0 * G * W) * Fc
                    Escompb = e0 * (1 - dt / DNA0)
                    if Escompb > Fys / Es: Escompb = Fys / Es
                    Pscompb = (Escompb * Es) * Ast
                    if DNA0 * G > dt: Pscompb = Pscompb - FcR * Ast
                    Mud = (Pcb) * (db - (DNA0 * G) / 2) + Pscompb * (db - dt)
                    Phi0 = 0.8 * Mud / Mu0
                if Phi0 < 0.6: Phi0 = 0.6
            elif Code == 2:
                Phi0 = 1.19 - 13 * ku0 / 12
                if Phi0 < PhiComp: Phi0 = PhiComp
                if RClass == "N":
                    if Phi0 > 0.8: Phi0 = 0.8
                else:
                    if Phi0 > 0.64: Phi0 = 0.64
            
            elif Code == 1 or Code > 8:
                Phi0 = 1.24 - 13 * ku0 / 12
                if Phi0 < PhiComp: Phi0 = PhiComp
                if RClass == "N":
                    if Phi0 > 0.85: Phi0 = 0.85
                else:
                    if Phi0 > 0.65: Phi0 = 0.65



        Pu = Puin[i] * 1000

        if Code == 7:
            if Pu == 0: Pu = 1
            Phi = PhiACI(Pu, Nut, Nuc, Phitens, PhiComp)
            Nub = 0. 
        else:
            if Pu == 0:
                Phi = Phi0
            else:
                Phi = PhiMom(Pu, Nu0t, Nub, Phitens, PhiComp, Phi0)

        Pu = Pu / Phi

        if Pu < Nub:
            XP = DNA0
        elif Pu < NuD:
            Xmin = DNAb
            XMax = D    # / G
            XP = Xmin + (XMax - Xmin) * (Pu - Nub) / (NuD - Nub)
        else:
            Xmin = D    #' / G
            XMax = namax
            XP = Xmin + (XMax - Xmin) * (Pu - NuD) / (Nu0c - NuD)


        X, Pc, Pst, Psb, Pcalc, Muc, Must, Musb, Mu, Est, Esb, ecb, SigC, Sigst, Sigsb, Sigcb, LAc = FindNA1_1(Fc, Pu, Code, D, W, dt, db, Ast, Asb, XP, Es, Eys, G, Fys, R, e0, DcFact)

        if Code == 7:
            if Esb < -0.002 and Esb > -0.005:
                PhiNew = 0.9
                Phi = 0
                Count = 0
                while  abs(Phi - PhiNew) > 0.001 and Count < 10:
                    Phi = PhiNew
                    PhiNew = PhiComp + (Phitens - PhiComp) * (-Esb - 0.002) / (0.003)
                    if PhiNew > Phitens:
                        PhiNew = Phitens
                    elif PhiNew < PhiComp:
                        PhiNew = PhiComp
                    
                    Pu = Puin[i] * 1000 / PhiNew
                    X, Pc, Pst, Psb, Pcalc, Muc, Must, Musb, Mu, Est, Esb, ecb, SigC, Sigst, Sigsb, Sigcb, LAc = FindNA1_1(Fc, Pu, Code, D, W, dt, db, Ast, Asb, XP, Es, Eys, G, Fys, R, e0, DcFact)
                    Count = Count + 1
                
                Phi = PhiNew
                
        # if DNA outside section find Mu by linear interpolation
        if Pu >= NuD:
            Phi = PhiComp
            Mu = Mud + (Mu0c * Sign - Mud) * (Pu - NuD) / (Nu0c - NuD)
            Mu = Mu / 1000000#
            Pcalc = Pu / 1000
                #GoTo results

        if CheckShear == True:
            UseSimple = ShearReo[8]
            if Code == 7 and Offs1 in (11, 12):
                return np.array(["Shear capacity not implemented for ACI"])
            Z = (LAc + db - D/2)
            # Find shear capacity
            if Offs1 not in (0,11) or Offs2 < 1:
                ShearOff = 1
            # elif Offs2 <= 2:
            else:
                ShearOff = 1 # Offs2
            # else:
            #     ShearOff = 2
            
            if Code < 3:
                Pstarv = Puin[i]
                if type(PreStressA) != np.ndarray:
                    ShearRes = ShearCap3600(InCells, ShearReo, Secti, Pstarv, Sign, ShearOff, Vu / 1000, Mstar, Tu / 1000000, Code=Code, Z=Z, PhiMom=Phi)
                else:
                    ShearRes = ShearCap3600(InCells, ShearReo, Secti, Pstarv, Sign, ShearOff, Vu / 1000, Mstar, Tu / 1000000, PreStressA, Code=Code, Z=Z, PhiMom=Phi)
                # if Offs1 in (0,11):
                #     if Offs2 > 0:
                #         UmomOut[i, 0] = ShearRes  #[Offs2-1,1]
                #         if i+1 >= NumOut: return UmomOut
                #     else:
                #         UmomOut = np.zeros((7,3), dtype=object)
                #         UmomOut[:,:] = ShearRes[0:7,:]
                #         # return UmomOut
                #         # UmomOut = ShearRes
                #         #Umoma = ShearRes
                if Offs1 != 11:
                    mUShear = Mu - (ShearRes[30, 1] * Z)/1000
                #     if Offs1 == 13:
                #         # Return data for optimum shear check
                #         UmomOut = np.zeros((6,1))
                #         UmomOut[0,0] = ShearRes[2,1]
                #         UmomOut[1,0] = ShearRes[2,1]-(Vu/1000)
                #         UmomOut[2,0] = mUShear * Phi
                #         UmomOut[3,0] = UmomOut[2,0]-Mstar
                #         UmomOut[4,0] = ShearReo[9]
                #         UmomOut[5,0] = ShearRes[17,1]
                #         if Offs2 > 0: UmomOut[0,0] = UmomOut[Offs2-1,0]
                #         return UmomOut 

            else:
                if Offs2 < 3:
                    UmomOut[i, 0] = ShearCapOld(InCells, ShearReo, D, Pu / 1000, Sign, ShearOff)
                else:
                    UmomOut[i, 0] = ""
        Dp = D
    #return np.array([dt, Astop, db, Asbot, NumOut, Nu0t, Mu0t, Nub, X, Phi])        
    # results:
        if Sign == -1:
            Muc = -Muc
            Temp = -Musb
            Musb = -Must
            Must = Temp
            Mu = -Mu

            Temp = -e0
            e0 = -ecb
            ecb = Temp
            Temp = -Est
            Est = -Esb
            Esb = Temp

            Temp = -Sigst
            Sigst = -Sigsb
            Sigsb = Temp
        Outcol = 0
        if Offs1 in (0, 1):
            Umoma[0, 0] = Pc * Phi
            Umoma[1, 0] = Pst * Phi
            Umoma[2, 0] = Psb * Phi
            Umoma[3, 0] = Pcalc * Phi

        if Offs1 in (0, 2):
            if Offs1 == 0: Outcol = 1
            Umoma[0, Outcol] = Muc * Phi
            Umoma[1, Outcol] = Must * Phi
            Umoma[2, Outcol] = Musb * Phi
            Umoma[3, Outcol] = Mu * Phi
            # Umoma[4, 0] = (Muc + Must + Musb) * Phi
            if CheckShear and UseSimple == False: 
                Umoma[4, Outcol] = mUShear * Phi 
            else: 
                Umoma[4, Outcol] = ""

        if Offs1 in (0, 3):
            if Offs1 == 0: Outcol = 2
            Umoma[0, Outcol] = Pc
            Umoma[1, Outcol] = Pst
            Umoma[2, Outcol] = Psb
            Umoma[3, Outcol] = Pcalc

        if Offs1 in (0, 4):
            if Offs1 == 0: Outcol = 3
            Umoma[0, Outcol] = Muc
            Umoma[1, Outcol] = Must
            Umoma[2, Outcol] = Musb
            Umoma[3, Outcol] = Mu
            if CheckShear and UseSimple == False: 
                Umoma[4, Outcol] = mUShear
            else: 
                Umoma[4, Outcol] = ""

        if Offs1 in (0, 5):
            if Offs1 == 0: Outcol = 4
            Umoma[0, Outcol] = e0
            Umoma[1, Outcol] = Est
            Umoma[2, Outcol] = Esb
            Umoma[3, Outcol] = ecb

        if Offs1 in (0, 6):
            if Offs1 == 0: Outcol = 5
            Umoma[0, Outcol] = SigC
            Umoma[1, Outcol] = Sigst
            Umoma[2, Outcol] = Sigsb
            Umoma[3, Outcol] = Sigcb

        if Offs1 in (0, 7):
            if Offs1 == 0: Outcol = 6
            Umoma[0, Outcol] = X
            Umoma[1, Outcol] = -LAc
            Umoma[2, Outcol] = Sign
            Umoma[3, Outcol] = ku0
            Umoma[4, Outcol] = Phi0
            Umoma[5, Outcol] = Phi
            if Code == 9 or Code == 10 or (Code == 1 and CodeVer in (2, 3)):
                Umoma[6, Outcol] = SBFA[0]
                Umoma[7, Outcol] = SBFA[1]
                Umoma[8, Outcol] = SBFA[2]
                Umoma[9, Outcol] = SBFA[3]
                Umoma[10, Outcol] = SBFA[4]
                Umoma[11, Outcol] = SBFA[5]
                Umoma[12, Outcol] = SBFA[6]

        if Offs1 in (0, 8):
            if Offs1 == 0: Outcol = 7 
            Umoma[0, Outcol] = Nub / 1000
            Umoma[1, Outcol] = Pcb / 1000
            Umoma[2, Outcol] = Pscompb / 1000
            Umoma[3, Outcol] = Pstensb / 1000
            Umoma[4, Outcol] = DNAb
            Umoma[5, Outcol] = Kub
            Umoma[6, Outcol] = G
            Umoma[7, Outcol] = R
            if Code == 7:
                Umoma[9, Outcol] = Nu0c / 1000 * PhiCompMax
            else:
                Umoma[8, Outcol] = Mub / 1000000#
                Umoma[9, Outcol] = Nu0c / 1000 * PhiComp
            Umoma[10, Outcol] = NuD / 1000 * PhiComp
            fctf = 0.6 * (Fc) ** 0.5
            Umoma[11, Outcol] = W * ((D) ** 2) / 6 * (fctf) / 1000000#
            
        if Offs1 in (0, 9):
            if Offs1 == 0: Outcol = 8
            Umoma[0, Outcol] = W
            Umoma[1, Outcol] = D
            Umoma[5, Outcol] = Diab
            Umoma[6, Outcol] = Numb
            Umoma[7, Outcol] = Covb
            Umoma[2, Outcol] = Diat
            Umoma[3, Outcol] = Numt
            Umoma[4, Outcol] = Covt
            Umoma[8, Outcol] = Fc
            Umoma[9, Outcol] = Fys
            Umoma[10, Outcol] = Es
            Umoma[11, Outcol] = RClass
            if type(ShearReo) == np.ndarray:
                Umoma[12, Outcol] = ShearReo[0]
                Umoma[13, Outcol] = ShearReo[1]
                Umoma[14, Outcol] = ShearReo[2]
                Umoma[15, Outcol] = ShearReo[3]
        
            Umoma[16, Outcol] = Puin[i]
            try:
                Umoma[17, Outcol] =  Muin[i]
            except:
                Umoma[17,Outcol] = ""


        if Offs1 in (0, 10):
            if Offs1 == 0: Outcol = 9
            if Code < 9:
                Ds = X * G
                if Ds > D: Ds = D
            else:
                if X > D: X = D
                Ds = X * G        
            Ac = Ds * W
            Umoma[0, Outcol] = Ds
            Umoma[1, Outcol] = Ac
            Umoma[2, Outcol] = Ast
            Umoma[3, Outcol] = Asb
            Umoma[4, Outcol] = Eys
            Umoma[5, Outcol] = dt
            Umoma[6, Outcol] = db
            Umoma[7, Outcol] = G
            Umoma[8, Outcol] = Nu0t / 1000 * Phitens
            if Code == 7:
                Umoma[9, Outcol] = Nu0c / 1000 * PhiCompMax
            else:
                Umoma[9, Outcol] = Nu0c / 1000 * PhiComp

            Umoma[10, Outcol] = R
            Umoma[11, Outcol] = NuD * PhiComp / 1000
            Umoma[12, Outcol] = G * R

        if Offs1 in (0, 11):
            if Offs1 == 0: Outcol = 10
            #  Return values for shear calc
            try:
                NRows = ShearRes.shape[0]
                NORows =NRows - 7
                if Offs1 == 0 and CheckShear :
                    try:
                        Umoma[0:7, Outcol] = ShearRes[0:7, 1]
                    except:
                        pass
                elif Offs1 == 11:
                    # Umoma =np.zeros((7, 3), dtype = object)
                    Umoma[0:7, Outcol] = ShearRes[0:7, 1]
            except:
                pass
        if Offs1 in (0, 12):
            if Offs1 == 0: Outcol = 11
            #  Return values for shear calc
            try:
                NRows = ShearRes.shape[0]
                NORows =NRows - 7
                # Umoma =np.zeros((NORows, 1), dtype = object)
                if Offs1 == 0 and CheckShear :
                    try:
                        Umoma[0:NORows, Outcol] = ShearRes[7:NRows, 1]
                    except:
                        pass
                elif Offs1 == 12:
                    # Umoma =np.zeros((NORows, 3), dtype = object)
                    Umoma[0:NORows, Outcol] = ShearRes[7:NRows, 1]
            except:
                pass
        if Offs1 == 0:
            if code == 7:
                UmomaC[:, 0:10, i] = Umoma[:, 0:10]
            else:    
                UmomaC[:, :, i] = Umoma
        else:
            if Offs1 < 13: #!= 11:
                if Offs2 > 0:
                    if Umoma.shape[1] > 1:
                        UmomOut[i, 0] =  Umoma[Offs2-1, 1]
                    else:
                        UmomOut[i, 0] =  Umoma[Offs2-1, 0]
                else:
                    UmomOut = Umoma
    if Offs1 == 0:
        return UmomaC
    else:
        return UmomOut

def FindNA1_1(Fc, Pu, Code, D, W, dt, db, Ast, Asb, XP, Es, Eys, G, Fys, R, e0, DcFact):
    # Dim A_ As Double, B_ As Double, c_ As Double
    # Dim asl As Double, Dst As Double
    # Dim Dccomp As Double, GB As Double, GTFAct As Double, GBFact As Double, SumFact As Double
    # Dim dna1 As Double, DNA2 As Double
    # Dim m As Long, n As Long
    FcR = R * Fc
    Pdiff = 2
    n = 0
    while Pdiff > 1 and n < 10:
        A_ = 0
        B_ = 0
        c_ = 0
        for m in range(2):
            if m == 0:
                Dst = dt
                asl = Ast
            else:
                Dst = db
                asl = Asb
            
            if abs(e0 * (1 - Dst / XP)) >= Eys:
                if Dst >= G * XP:
                    B_ = B_ - (Fys * asl)
                else:
                    B_ = B_ + ((Fys - FcR) * asl)
            else:
                if Dst >= G * XP:
                    B_ = B_ + e0 * Es * asl
                else:
                    B_ = B_ + (e0 * Es - FcR) * asl
                c_ = c_ - e0 * Dst * Es * asl

        if Code < 9:
            if XP <= D / G:
                A_ = FcR * G * W
            else:
                B_ = B_ + W * D * FcR
        else:
            if XP <= D / G:
                A_ = FcR * G * W
            else:
                B_ = B_ + W * G * FcR

        B_ = B_ - Pu
        if A_ == 0:
            X = -c_ / B_
        else:
            if B_ ** 2 - 4 * A_ * c_ > 0: dna1 = (-B_ + (B_ ** 2 - 4 * A_ * c_) ** 0.5) / (2 * A_)
            if B_ ** 2 - 4 * A_ * c_ > 0: DNA2 = (-B_ - (B_ ** 2 - 4 * A_ * c_) ** 0.5) / (2 * A_)
            if dna1 > 0: 
                X = dna1 
            else: 
                X = DNA2

        Dccomp = X * G

        Est = e0 * (1 - dt / X)
        Esb = e0 * (1 - db / X)

        if Code < 9:
            Ds = X * G
            if Ds > D: Ds = D
        else:
            if X > D: X = D
            Ds = X * G
        
        Ac = Ds * W
        SigC = Fc * R
        Pc = Ac * SigC / 1000

        Sigst = Est * Es
        if Sigst > Fys: Sigst = Fys
        if Sigst < -Fys: Sigst = -Fys
        Sigsb = Esb * Es
        if Sigsb > Fys: Sigsb = Fys
        if Sigsb < -Fys: Sigsb = -Fys

        Pst = Sigst * Ast / 1000

        if Ds > dt: Pst = Pst - Ast * SigC / 1000
        Psb = Sigsb * Asb / 1000
        if Ds > db: Psb = Psb - Asb * SigC / 1000

        Pcalc = (Pc + Pst + Psb)

        Pdiff = abs(Pcalc * 1000 - Pu)

        #return PDiff

        XP = (XP + X) / 2
        n = n + 1
    

    ecb = e0 * (X - D) / X
    Sigcb = SigC * ecb / e0

    if X * (1 - DcFact) <= D / 2:
        LAc = D / 2 - X * (1 - DcFact)
    else:
        LAc = 0

    LAst = -dt + D / 2
    LAsb = -db + D / 2
    Muc = (Pc * LAc) / 1000
    Must = (Pst * LAst) / 1000
    Musb = (Psb * LAsb) / 1000
    Mu = Muc + Must + Musb
    return X, Pc, Pst, Psb, Pcalc, Muc, Must, Musb, Mu, Est, Esb, ecb, SigC, Sigst, Sigsb, Sigcb, LAc






def PhiMom(Pu, Nu0t, Nub, Phitens, PhiComp, Phi0):

    if Pu == 0:
        Phi_M = Phi0
    else:
        if Pu < 0:
            phib = 4 * (Phitens - Phi0) * Pu / Nu0t
            if Phi0 < Phitens:
                Phi_M = (Phi0 + (Phi0 ** 2 + phib) ** 0.5) / 2
                if Phi_M > Phitens: Phi_M = Phitens
                if Phi_M < PhiComp: Phi_M = PhiComp
            else:
                Phi_M = Phitens
        else:
            if Phi0 == PhiComp:
                Phi_M = PhiComp
            else:
                phib = 4 * (Phi0 - PhiComp) * (Pu) /  abs(Nub)
                if phib > Phi0 ** 2:
                    Phi_M = PhiComp
                else:
                    Phi_M = (Phi0 + (Phi0 ** 2 - phib) ** 0.5) / 2
                if Phi_M > Phitens: Phi_M = Phitens
                if Phi_M < PhiComp: Phi_M = PhiComp
    return Phi_M

def PhiACI(Pu, Nut, Nuc, Phitens, PhiComp):
#     Dim phib As Double

    if Pu <= Nut * Phitens:
        Phi_ACI = Phitens
    elif Pu >= Nuc * PhiComp:
        Phi_ACI = PhiComp
    else:
        Phi_ACI = Phitens - (Phitens - PhiComp) * (Pu - Nut * Phitens) / (Nuc * PhiComp - Nut * Phitens)
    
    if Phi_ACI > Phitens: Phi_ACI = Phitens
    if Phi_ACI < PhiComp: Phi_ACI = PhiComp

    return Phi_ACI

@xl_func
@xl_arg('InCells', 'numpy_column<var>')
@xl_arg('Puin', 'numpy_column')
@xl_arg('Muin', 'numpy_column')
@xl_arg('VTuin', 'numpy_array', ndim = 2)
@xl_arg('ShearReo', 'numpy_column')
@xl_arg('Code', 'int')
@xl_arg('AdjustTheta', 'bool')
@xl_arg('AdjustTor', 'bool')
@xl_arg('AdjustAx', 'bool')
@xl_arg('Offs1', 'int')
@xl_arg('SectionA', 'numpy_array', ndim = 2)
@xl_arg('PreStressA', 'numpy_column<var>')
# @xl_return('numpy_array<var>')
def OptShearCap3600(InCells, Puin, Muin,  VTuin, ShearReo, Code = 1, AdjustTheta = True, AdjustTor = True, AdjustAx = True, \
    Offs1 = 0, PreStressA = []):
    '''
   Shear capacity of a rectangular section to AS 3600-2018 or AS 5100.5-2017 with applied shear set  equal to capacity 
   and moment and torsion ratios as input
   Compression strut angle adjusted if necessary to optimise capacity for input moment ratio.
    '''
    Vtol = 0.001
    outA = np.zeros((1,5))
    if VTuin[0,0] == 0:
        # Return unreduced moment capacity and shear capacity = 0
        res = py_Umom(InCells, Puin, 2, 4, Muin, [] , ShearReo, Code, VTuin )
        outA[0,1] = res
        outA[0,4] = 50
        return outA
    Shearcap = py_Umom(InCells, Puin, 13, 1, Muin, [] , ShearReo, Code, VTuin )
    if Shearcap[0] < VTuin[0,0]:
        maxcap = VTuin[0,0]*5
        mincap = Shearcap[0]/5
    else:
        maxcap = Shearcap[0]*5
        mincap = VTuin[0,0]/5
    
    # Set ratios Moment/Shear (MoV), Torsion/Shear (ToV) and Axial/Shear (PoV)
    global MoV 
    MoV= Muin[0]/VTuin[0,0]
    
    global ToV
    if AdjustTor:
        if VTuin.shape[1] > 1: ToV = VTuin[0,1]/VTuin[0,0]
    else:
        ToV = 0
        Vstar = VTuin[0,0]
        VTuin = np.zeros((1,2))
        VTuin[0,0] = Vstar
    global PoV
    if AdjustAx: 
        PoV = Puin[0]/VTuin[0,0]
    else:
        PoV = 0
    
    its = 0
    # create list of arguments for the py_Umom function, called by the Scipy brentq function
    args = [InCells, Puin, 13, 1, Muin, [] , ShearReo, Code, VTuin] 
    
    # Use scipy.optimize.brentq to adjust the input shear force to be equal to the design capacity
    try:
        res  = sopt.brentq(call_Umom, mincap, maxcap, args = args, maxiter = 100)  
    except:
        outA[0,0] = 1
        return outA

    # Recalculate shear and adjusted moment capacity
    VTuin[0,0] = res
    if AdjustTor: VTuin[0,1] = res*ToV
    Muin[0] = res*MoV
    if AdjustAx: Puin[0] = res*PoV
    res = py_Umom(InCells, Puin, 13, 1, Muin, [] , ShearReo, Code, VTuin )

    # If adjusted moment capacity >= M*: return results 
    if res[3] >= 0:
        outA[0,0] = res[0,0] - max(res[1,0],0)
        outA[0,1] = res[2,0] - res[3,0]
        outA[0,2] = res[1,0]
        outA[0,3] = res[3,0]
        outA[0,4] = res[5,0]
        return outA
    
    if AdjustTheta:
        minang = res[5] - 0.1
        maxang = 50
        # Check adjusted moment capacity with Theta = maxang (50 degrees)
        ShearReo[9] = maxang
        res = py_Umom(InCells, Puin, 13, 1, Muin, [] , ShearReo, Code, VTuin )
    
    if res[2] < res[0] * MoV:
        # Capacity controlled by adjusted moment capacity
        res  = sopt.brentq(call_Umom3, mincap, maxcap, args = args, maxiter = 50)
        args[4][0] = res*MoV
        args[8][0,0] = res
        if AdjustTor: args[8][0,1] = res * ToV
        if AdjustAx: args[1][0] = res * PoV
        res = py_Umom(*args)
        outA[0,0] = res[0,0] - max(res[1,0], 0)
        outA[0,1] = res[2,0] - max(res[3,0],0)
        outA[0,2] = res[1,0]
        outA[0,3] = res[3,0]
        outA[0,4] = res[5,0]
        if outA[0,2] >= 0: return outA

    # Adjust Theta to equalise V*/phiVu and M*/phiMu
    its = 1
    while (abs(res[1]) > Vtol or abs(res[3]) > Vtol) and its < 100:
        if res[3] != 0:
            minang = 20.
            args2 = args.copy()
            try:
                ang  = sopt.brentq(call_Umom2, minang, maxang, args = args2) 
            except:
                outA[0, 0]=its+2
                return outA
            
            args[6][9] = ang
            res  = sopt.brentq(call_Umom, mincap, maxcap, args = args, maxiter = 20)
            VTuin[0,0] = res
            if AdjustTor: VTuin[0,1] = res*ToV
            Muin[0] = res*MoV
            if AdjustAx: Puin[0] = res*PoV
            res = py_Umom(*args)
        
        its = its+1
    outA[0,0] = res[0,0] - max(res[1,0],0)
    outA[0,1] = res[2,0] - max(res[3,0],0)
    outA[0,2] = res[1,0]
    outA[0,3] = res[3,0]
    outA[0,4] = res[5,0]
    return outA
   

def call_Umom(Vstar, args):
    args[8][0,0] = Vstar
    args[4][0] = Vstar * MoV
    if ToV != 0: args[8][0,1] = Vstar * ToV
    if PoV != 0: args[1][0] = Vstar * PoV
    res = py_Umom(*args )
    return res[1]
 

def call_Umom2(ang, args):
    args[6][9] = ang
    res = py_Umom(*args )
    return res[2,0]/res[0,0] -  MoV

def call_Umom3(Vstar, args):
    args[8][0,0] = Vstar
    args[4][0] = Vstar * MoV
    if ToV != 0: args[8][0,1] = Vstar * ToV
    if PoV != 0: args[1][0] = Vstar * PoV
    res = py_Umom(*args)
    return res[3]

@xl_func
@xl_arg('InCells', 'numpy_column<var>')
@xl_arg('Puin', 'numpy_column')
@xl_arg('Muin', 'numpy_column')
@xl_arg('ShearReo', 'numpy_column')
@xl_arg('Code', 'int')
@xl_arg('VTuin', 'numpy_array', ndim = 2)
@xl_return('numpy_array<var>')
def OptShear(InCells, Puin, Muin = [], ShearReo = [], Code = 1, VTuin = []):
    MoV = Muin[0]/VTuin[0,0]
    args = [InCells, Puin, 13, 2, Muin, [] , ShearReo, Code, VTuin, MoV]
    pfun = call_Umom3
    x0 = [VTuin[0,0], Muin[0]]

    # res = sopt.minimize(pfun, x0, args = args, method = smethod, jac = jac, hess = hess, hessp = hessp, bounds = bounds, constraints = cons, tol = tolval, callback = callback, options = opt)
    res = sopt.minimize(pfun, x0, args = args, method = 'BFGS')
    return res.x

@xl_func
@xl_arg('InCells', 'numpy_column<var>')
@xl_arg('ShearReo', 'numpy_column<var>')
@xl_arg('Pustar', 'float')
@xl_arg('Offs2', 'int')
@xl_arg('Vustar', 'float')
@xl_arg('Mstar', 'float')
@xl_arg('Tustar', 'float')
@xl_arg('Code', 'int')
@xl_return('numpy_array<var>')
def ShearCap3600(InCells, ShearReo, Secti, Pustar, Sign, Offs2, Vustar, Mstar = 0, Tustar = 0, PreStressA = [], Code = 1, Z = 0.0, PhiMom = 0.0, Transfer = False):
    '''
   Shear capacity of a rectangular section to AS 3600-2018 or AS 5100.5-2017
    '''
    Epsxmax = 0.003
    if Code > 2 : return "This function is for AS 3600(2018) and AS 5100(2017) only"
    ShSign = -1 if Vustar < 0 else 1
         
    InRows = InCells.shape[0]
    if len(ShearReo) == 0:
        ReoRows = 0
        PhiV = 0.7
    else:
        ReoRows = ShearReo.shape[0]
        for i in range(0, ReoRows):
            if ShearReo[i] == None: ShearReo[i] = 0.0
        if ReoRows > 5: PhiV = ShearReo[5]
        # if PhiV == None: PhiV = 0
    if ReoRows > 7: Dg = ShearReo[7]
    if Dg == 0: Dg = 16
    if ReoRows > 8:  
        UseSimplified = ShearReo[8]
    else:
        UseSimplified = False
    Thetamin = 29
    if ReoRows > 9:  
        Thetamin = ShearReo[9]
        if Thetamin > 29:
            Epsxmin = (Thetamin - 29) / 7000 
        else: 
            Epsxmin = 0
        if Epsxmin > Epsxmax: Epsxmin = Epsxmax
    
    W = InCells[0]
    Fc = InCells[8]
    
    #' Cl 8.2.4.1
    RtFc = Fc ** 0.5
    if RtFc > 8: RtFc = 8
    Fst = InCells[9]

    Dias = ShearReo[0]
    Diasi = ShearReo[1]
    Nums = ShearReo[2]
    S = ShearReo[3]
    fysv = ShearReo[4]
    try:
        D = Secti[0]
    except:
        D = 0
    if D == 0: D = InCells[1]
    Ac = W * D
    Covt = InCells[4]
    Covb = InCells[7]
    Fys = InCells[9]
    Es = InCells[10]
    Ec = 0.
    if InRows > 14: Ec = InCells[14]
    
    #' Concrete E 3.1.2
    if Ec == 0:
        if Fc > 40:
            Ec = 2400 ** 1.5 * (0.024 * Fc ** 0.5 + 0.12)
        else:
            Ec = 2400 ** 1.5 * (0.043 * Fc ** 0.5)
    
    #' For check if shear reo required (8.2.1.6) see ResA(23)
       
    #' Find minimum shear steel area 8.2.1.7
    if ReoRows > 6: 
        Covs = ShearReo[6] 
    else: 
        Covs = Covb
    Acp = W * D
    Uc = (W + D) * 2
    Asvmin = S * 0.08 * RtFc * W / fysv  #' 8.2.1.7
    
    if Code == 2:
        Asvmin5100 = 0.35 * W * S / fysv #' 8.2.1.7(5100)
        if Asvmin < Asvmin5100: Asvmin = Asvmin5100
    
    
    Asvi = (Nums * (Diasi / 2) ** 2) * np.pi
    Asv = (2 * (Dias / 2) ** 2) * np.pi + Asvi
    if PhiV == 0:
        if (Code == 1 and Asv > Asvmin): 
            PhiV = 0.75 
        else: 
            PhiV = 0.7
    
    ResA = np.zeros(36)
    ResA2 = np.zeros((36,3), dtype = object)
    ResA2[0,0] = "Phi.Vuc"
    ResA2[0,2] = "kN"
    ResA2[1,0] = "Phi.Vus"
    ResA2[1,2] = "kN"
    ResA2[2,0] = "Phi.Vu"
    ResA2[2,2] = "kN"
    ResA2[7,0] = "Acp"
    ResA2[7,1] = Acp
    ResA2[7,2] = "mm2"
    ResA2[8,0] = "Uc"
    ResA2[8,1] = Uc
    ResA2[8,2] = "mm"
    ResA2[9,0] = "Asvmin (8.2.1.7)"
    ResA2[9,1] = Asvmin
    ResA2[9,2] = "mm2"
    ResA2[10,0] = "Asv"
    ResA2[10,1] = Asv
    ResA2[10,2] = "mm2"
    ResA2[11:,0] = ""
    ResA2[11:,2] = ""

    # Prestress input to be added
    Pv = 0.
    Gammap = 0.
    Gammap_r = 0.
    Pstot = 0.
    Ep = 0.
    Apst = 0. 

    ResA2[11, 0] = "Not used"
    ResA2[11, 1] = ""
    ResA2[11, 2] = ""

    try:
        Astop = Secti[1]
    except:
        Astop = 0
    try:
        Asbot = Secti[2]
    except:
        Asbot = 0
    if Astop == 0: Astop = np.pi * (InCells[2] / 2) ** 2 * InCells[3]
    if Asbot == 0: Asbot = np.pi * (InCells[5] / 2) ** 2 * InCells[6]
    if Sign >= 0:
        d0 = D - InCells[5] / 2 - InCells[7]
        Asc = Astop
        Ast = Asbot
    else:
        d0 = D - InCells[2] / 2 - InCells[4]
        Asc = Asbot
        Ast = Astop
        
    #  8,2.1.3 Vertical component of prestress
    if Pv >= 0: 
        Gammap = 0.9 
    else: 
        Gammap = 1.15
    #  Gammap_r used where AS 5100 may require Pv set to zero: 8.2.1.6, 8.2.3.1, 8.2.3.3, 8.2.4.5, 8.2.7
    Gammap_r = 1.2
    if Code == 2:  
        if Pv > Vustar: Gammap_r = 0
    
    
    #  Convert Vustar and Tustar to N and Nmm
    Vustar = Vustar * 1000
    Tustar = abs(Tustar) * 1000000
    #  Find cracking torsion 8.2.1.2
    if Code == 1:
        ResA2[13, 0] = "V* - Gammap * Pv"
    else:
        ResA2[13, 0] = "Vu*eff"

    Uh = 0.
    A0h = 0.
    A0 = 0.
    CombinedVT = False
    Vustareff = 0.
    ResA2[12,2] = ""
    ResA2[13,2] = "kN"
    if Tustar != 0:
        Tcr = 0.33 * (RtFc) * Acp**2 / Uc
        
        ResA2[12,0] = "Phi.Tcr (8.2.1.2)"
        ResA2[12,1] = PhiV * Tcr / 1000000#
        ResA2[12,2] = "kNm"

        if abs(Tustar) > 0.25 * PhiV * ResA2[12, 1] * 1000000:
            CombinedVT = True
            Uh = 2 * ((W - Covs * 2 - Dias) + (D - Covt - Covb + Dias))
            A0h = (W - Covs * 2 - Dias) * (D - Covt - Covb + Dias)
            A0 = 0.85 * A0h
            if Code == 2:
           # Effective shear force (AS 5100 only)
                Vustareff = ((Vustar ** 2 + (0.9 * Tustar * Uh / (2 * A0)) ** 2) ** 0.5) / 1000
                ResA2[13, 1] = Vustareff
            ResA2[28, 0] = "Uh"
            ResA2[29, 0] = "A0h"
            ResA2[28, 1] = Uh
            ResA2[29, 1] = A0h
            ResA2[28, 2] = "mm"
            ResA2[29, 2] = "mm2"

    else:
        ResA2[12, 0] = "N/A"
        if Code == 1: 
            # ResA2[13,0] = "V* - Gammap.Pv" 
            ResA2[13,1] = (Vustar - Gammap * Pv) / 1000
        else: 
            ResA2[13,0] = "Vu*eff"
            ResA2[13,1] = Vustar/ 1000

    
        
    
    # ' Effective shear depth 8.2.1.9
    # ' Add AS5100 depth between comp and tens centroids if provided
    Dv = 0.9 * d0
    if Dv < 0.72 * D: Dv = 0.72 * D
    ResA2[14,0] = "Dv (8.2.1.9)"
    ResA2[14, 1] = Dv
    ResA2[14, 2] = "mm"
    Bv = W  #- Dias - Covs * 2

    ResA2[17,0] = "Thetav (8.2.4.2(1))"
    ResA2[18, 0] = "Kv (8.2.4.2(2))"
    ResA2[17,2] = "degrees"
    ResA2[18, 2] = ""

    
    if UseSimplified:
    #  Simplified concrete shear strength 8.2.4.3
        ResA2[17, 0] = "Thetav (8.2.4.3)"
        ResA2[18, 0] = "Kv (8.2.4.3)"
        ResA2[17, 1] = 36.
        Thetav = 36. * np.pi / 180
        if Asv < Asvmin:
            Kv = 200 / (1000 + 1.3 * Dv)
            if Kv > 0.15: Kv = 0.15
            if Code == 2 and Kv > 0.1: Kv = 0.1
        else:
            Kv = 0.15
        ResA2[18, 1] = Kv        
    
    else:
    #  ' General method 8.2.4.2
    #  ' Determine epsx
    

        ResA2[19, 2] = ""
        ResA2[22, 2] = ""
        Mstarv = abs(Mstar) * 1000000.
        NStar = -Pustar * 1000
        if Mstarv < abs(Vustar - Pv) * Dv: Mstarv = (Vustar - Pv) * Dv
        if CombinedVT:
            # ' Use 8.2.4.2.3
            if Code == 1:
                Epsx = (abs(Mstarv / Dv) + ((abs(Vustar) - Gammap * Pv) ** 2 + (0.9 * Tustar * Uh / (2 * A0)) ** 2) ** 0.5 + 0.5 * NStar - Pstot) / (2 * (Es * Ast + Ep * Apst))
            else:
                Epsx = (abs(Mstarv / Dv) + ((abs(Vustar) - Pv)**2 + (0.9 * Tustar * Uh / (2 * A0))**2)**0.5 + 0.5 * NStar - Pstot) / (2 * (Es * Ast + Ep * Apst))
            
#             '            ResA(16, 1) = abs(Mstarv / Dv)
# '            ResA(17, 1) = (abs(Vustar) - Gammap * Pv)**2
# '            ResA(18, 1) = ((0.9 * Tustar * Uh / (2 * A0))**2)
# '            ResA(19, 1) = 0.5 * Pustar - Pstot
# '            ResA(20, 1) = (2 * (Es * Ast + Ep * Apst))
# '            ASShear = ResA
# '            Exit Function
            
            if Epsx > 0.003: Epsx = 0.003
            if Epsx < 0:
                Epsx = Epsx * (2 * (Es * Ast + Ep * Apst)) / (2 * (Es * Ast + Ep * Apst + Ec * Ac / 2))
                if Epsx < -0.0002: Epsx = -0.0002
            
            ResA2[19, 0] = "Epsx (8.2.4.2.3)"
            
        else:
            # 'Use 8.2.4.2.2
            if Code == 1:
                Epsx = (abs(Mstarv / Dv) + abs(Vustar) - Gammap * Pv + 0.5 * NStar - Pstot) / (2 * (Es * Ast + Ep * Apst))
            else:
                Epsx = (abs(Mstarv / Dv + Vustar) - Pv + 0.5 * NStar - Pstot) / (2 * (Es * Ast + Ep * Apst))
        
            if Epsx > 0.003: Epsx = 0.003
            if Epsx < 0:
                Epsx = Epsx * (2 * (Es * Ast + Ep * Apst)) / (2 * (Es * Ast + Ep * Apst + Ec * Ac / 2))
                if Epsx < -0.0002: Epsx = -0.0002
            
            ResA2[19, 0]  = "Epsx (8.2.4.2.2)"

        if Thetamin > 29:
            if Epsx < Epsxmin: Epsx = Epsxmin
        
        ResA2[19, 1] = Epsx
            # ' Find Kdg 8.2.4.2
        if Fc <= 65:
            Kdg = 32 / (16 + Dg)
            if Kdg < 0.8: Kdg = 0.8
        else:
            Kdg = 2
    # ' Find kv and theta 8.2.4.2.1
        if Asv < Asvmin:
            Kv = (0.4 / (1 + 1500 * Epsx)) * (1300 / (1000 + Kdg * Dv))
        else:
            Kv = (0.4 / (1 + 1500 * Epsx))
    
        ResA2[18, 1] = Kv
        Thetav = 29 + 7000 * Epsx
        ResA2[17, 1] = Thetav
        Thetav = Thetav * np.pi / 180

    CotTheta = 1 / np.tan(Thetav)
        #  ' 8.2.3.3 Web crushing limits
    # 'cot(alphav) assumed = 0
    if Code == 1:
        Vumax = 0.55 / 1000 * (0.9 * Fc * W * Dv * (CotTheta / (1 + CotTheta**2)))
# '    ElseIf Transfer = True Then
# '        Vumax = 0.55 / 1000 * (0.9 * Fc * W * Dv * (CotTheta / (1 + CotTheta**2)) + Pv * Gammap_r)
    else:
        Vumax = 0.55 / 1000 * (Fc * W * Dv * (CotTheta / (1 + CotTheta**2)) + Pv * Gammap_r)
    
    ResA2[15, 0] = "Phi.Vumax (8.2.3.3)"
    ResA2[15, 1] = Vumax * PhiV
    ResA2[15, 2] = "kN"
    # 'If Vumax * PhiV < PhiVu Then PhiVu = Vumax * PhiV

    if CombinedVT:
        if Code == 1:
            Vustareff = W * Dv / 1000 * ((Vustar / (W * Dv))**2 + (Tustar * Uh / (1.7 * A0h**2))**2)**0.5
        else:
            Vustareff = W * Dv / 1000 * (((Vustar - Pv * Gammap_r) / (W * Dv))**2 + ((Tustar * Uh / (1.7 * A0h**2))**2))**0.5

    ResA2[16, 0] = "Vustareff (web crushing)"
    ResA2[16, 1] = Vustareff
    ResA2[16, 2] = "kN"

    Vuc = Kv * W * Dv * RtFc
    ResA2[20, 0] = "Vuc"
    ResA2[20, 1] = Vuc
    ResA2[20, 2] = "N"
    ResA2[0, 1] = PhiV * Vuc / 1000 * ShSign

# ' Check if shear reo required, 8.2.1.6
    if Code == 1:
        Ks = 0.5
        if D < 650:
            Ks = (1000 - D) / 700
            if Ks > 1. : Ks = 1.
        MaxV = Ks * PhiV * Vuc
        if (D >= 750) or (CombinedVT == True) or ((Vustar - Gammap * Pv) > MaxV): 
            Transrequired = True
        else:
            Transrequired = False
    else:
        Ks = 0.5
        MaxV = Ks * PhiV * (Vuc + Gammap_r * Pv)
        if (D >= 750) or (CombinedVT == True) or (Vustar > MaxV): 
            Transrequired = True 
        else:
            Transrequired = False
    
    ResA2[21, 0] = "Ks * PhiV * Vuc"
    ResA2[21, 1] = MaxV / 1000
    ResA2[21, 2] = "kN"
    ResA2[22, 0] = "Trans. reo. required (8.2.1.6)"
    ResA2[22, 1] = Transrequired
  
    if Asv == 0 :
        PhiVu = ResA2[0, 1]
        Vus = 0.0
    else:
        Vus = (Asv * fysv * Dv / S) / tan(Thetav)
    
    ResA2[23, 0] = "Vus (8.2.5.2(1))"
    ResA2[23, 1] = Vus
    ResA2[23, 2] = "N"
    ResA2[1, 1] = PhiV * Vus / 1000 * ShSign
    PhiVu = (ResA2[0, 1] + ResA2[1, 1])
    if Code == 2 : PhiVu = PhiVu + PhiV * Pv * Gammap_r / 1000
    ResA2[2, 1] = PhiVu
    if UseSimplified:
        if Offs2 > 1:
            return ResA2[Offs2-1, 1]
        else:
            return ResA2
# ' Minimum torsion steel 8.2.5.5
    ResA2[34, 0] = "Aswmin (8.2.5.5)"
    ResA2[34, 2] = "mm2"
    Aswmin = 0.
    if CombinedVT: Aswmin = 0.25 * Tcr * S / (2 * A0 * fysv * CotTheta)
    if Code == 1:
        ResA2[34, 1] = Aswmin
    else:
        Aswmin = Aswmin * 4
        Y1 = D
        if W > Y1: Y1 = W
        Y1 = Y1 - Covs * 2 - Dias
        Aswmin2 = 0.2 * Y1 * S / fysv
        if Aswmin2 > Aswmin: Aswmin = Aswmin2
        ResA2[34, 1] = Aswmin
    
    if Aswmin > Asvmin / 2:
        Asvmin = Aswmin * 2
        ResA2[9, 0] = "Asvmin (8.2.5.5)"
        ResA2[9, 1] = Asvmin

#  ' Torsional resistance, 8.2.5.6
#     'Transverse steel area required for shear
   
    Vusreq = (Vustar - ResA2[0, 1] * 1000) / PhiV
    Asvreq = (Vusreq * S / (fysv * Dv * CotTheta))
    Aleg = (Dias)**2 * np.pi / 4
    if Nums > 0: Asvreq = Asvreq - Asvi
    if Asvreq > 0:
        Asw = (Aleg * 2 - Asvreq) / 2
    else:
        Asw = Aleg
  
    Tus = 2 * A0 * (Asw * fysv / S) * CotTheta
    
    ResA2[24, 0] = "Asvreq"
    ResA2[24, 1] = Asvreq
    ResA2[24, 2] = "mm2"
    ResA2[25, 0] = "Asw"
    ResA2[25, 1] = Asw
    ResA2[25, 2] = "mm2"
    ResA2[26, 0] = "Phi.Tus (8.2.5.6)"
    ResA2[26, 1] = Tus * PhiV / 1000000
    ResA2[26, 2] = "kNm"
    ResA2[27, 0] = "Phiv"
    ResA2[27, 1] = PhiV
    ResA2[27, 2] = ""

 #' Additional longitudinal steel 8.2.7
    if Code ==1 :
        if 0.5 * (abs(Vustar) + PhiV * Vuc - Gammap * Pv) < abs(Vustar) - Gammap * Pv :
            DelFtd = CotTheta * 0.5 * (abs(Vustar) + PhiV * Vuc - Gammap * Pv)
        else:
            DelFtd = CotTheta * (abs(Vustar) - Gammap * Pv)

        # U0 = 0.92Uh
        if CombinedVT: DelFtd = DelFtd + 0.5 * Tustar * Uh * 0.92 / (2 * A0) * CotTheta
    else:
        DelFtd = (abs(Vustar) - 0.5 * PhiV * Vus - Gammap * Pv)
        if DelFtd < 0 : DelFtd = 0
        if CombinedVT : DelFtd = (DelFtd**2 + (0.45 * Tustar * Uh / (2 * A0))**2)**0.5
        DelFtd = DelFtd * CotTheta * (PhiMom / PhiV)
    
    if DelFtd < 0: DelFtd = 0
    ResA2[30, 0] = "DeltaFtd (8.2.7)"
    ResA2[30, 1] = DelFtd / 1000
    ResA2[30, 2] = "kN"
    Astv = DelFtd / Fst
    ResA2[31, 0] = "Astv"
    ResA2[31, 1] = Astv
    ResA2[31, 2] = "mm2"
    ResA2[32, 0] = "Ast"
    ResA2[32, 1] = Ast
    ResA2[32, 2] = "mm2"
    ResA2[33, 0] = "A0"
    ResA2[33, 1] = A0
    ResA2[33, 2] = "mm2"
    ResA2[35, 0] = "Z"
    ResA2[35, 1] = Z
    ResA2[35, 2] = "mm"
  
#  ' 8.2.8 Proportioning longitudinal reinforcement
    if Z != 0: 
    #' tension side
        Ttd = Mstarv / Z + NStar / 2 + DelFtd
        # ' compression side
        Tcd = -Mstarv / Z + NStar / 2 + DelFtd
        if Tcd < 0: Tcd = 0

    if PhiMom > 0:
        ResA2[3, 0] = "Ttd / PhiMom (8.2.8)"
        ResA2[3, 1] = Ttd / (PhiMom * 1000)
        ResA2[3, 2] = "kN"
        ResA2[4, 0] = "Max steel tension"
        ResA2[4, 1] = (Ast * Fys + Pstot) / 1000
        ResA2[4, 2] = "kN"
# '        If ResA2[5, 2) < ResA2[4, 2) Then
# '            ResA2[33, 1) = "Vumax-tension steel limit"
# '            DelFtdMax = 1

        ResA2[5, 0] = "Tcd / PhiM"
        ResA2[5, 1] = Tcd / (PhiMom * 1000)
        ResA2[5, 2] = "kN"
        ResA2[6, 0] = "Max tension in compression steel"
        ResA2[6, 1] = Asc * Fys / 1000
        ResA2[6, 2] = "kN"

    if Offs2 > 1:
        return ResA2[Offs2-1, 1]
    else:
        return ResA2

#     return ResA2
#     Dg = 16
#     UseSimplified = True
   

#     Dias = 0
#     Nums = 0
#     S = 0
#     fysv = 0

#     W = InCells[0]
#     D = InCells[1]
#     Ac = W * D
#     Covt = InCells[4]
#     Covb = InCells[7]
#     Covs = Covb
#     Es = InCells[10]
#     Ec = 0
#     if InCells.shape[0] > 14: Ec = InCells[14]
#     if Ec == 0:
#         if Fc > 40:
#             Ec = 2400 ** 1.5 * (0.024 * Fc ** 0.5 + 0.12)
#         else:
#             Ec = 2400 ** 1.5 * (0.043 * Fc ** 0.5)

#     PhiV = 0.
#     Covs = 0.
#     Dg = 0.
#     UseSimplified = False 
#     Kmin = 0.
#     if type(ShearReo) == np.ndarray:
#         NumRows = ShearReo.shape[0]
#         Dias = ShearReo[0]
#         Nums = ShearReo[1]
#         S = ShearReo[2]
#         fysv = ShearReo[3]
#         if NumRows > 4: 
#             if ShearReo[4] > 0: PhiV = ShearReo[4]
#         if NumRows > 5: 
#             if ShearReo[5] > 0: Covs = ShearReo[5] 
#         if  NumRows > 6: 
#             if ShearReo[6] > 0: Dg = ShearReo[6]  
#         if  NumRows > 7: 
#             if ShearReo[7] == 1: UseSimplified = True
#         if  NumRows > 8: 
#             if ShearReo[8] > 0: Kmin = ShearReo[8]
#     else:
#         S = 1000
#         fysv = InCells[9]
        
#     if Fc <= 65:
#         Kdg = 32 / (16 + Dg)
#         if Kdg < 0.8: Kdg = 0.8
#     else:
#         Kdg = 2
    
#     RtFc = Fc ** 0.5
#     if RtFc > 8.: RtFc = 8.
#     Fst = InCells[9]

    

#     Acp = W * D
#     Uc = (W + D) * 2
#     Asv = Nums * (Dias / 2) ** 2 * pi
    
#     #if Asv > 0:
#     Asvmin = S * 0.08 * RtFc * W / fysv # 8.2.1.7
#     if Code == 2:
#         Asvmin5100 = 0.35 * W * S / fysv # 8.2.1.7(5100)
#         if Asvmin < Asvmin5100: Asvmin = Asvmin5100
#     #else:
#     #    Asvmin = 0.

#     if PhiV == 0:
#         if Code == 1 and Asv >= Asvmin:
#             PhiV = 0.75
#         else:
#             PhiV = 0.7

#     Pv = 0.
#     Pstot = 0.
#     Apst = 0
#     Ep = 0.
#     Sigmacp = 0.
#     if type(PreStressA) == np.ndarray:
#         NumRows = PreStressA.shape[0]
#         Pst = PreStressA[0]*1000
#         Psb = PreStressA[1]*1000
#         Pstot = Pst + Psb
#         if NumRows > 2:
#             Psp = PreStressA[2]*1000
#             Pstot = Pstot + Psp
#         if NumRows > 3: Apst = PreStressA[3]
#         if NumRows > 4: Dpst = PreStressA[4]
#         if NumRows > 5: Pv = PreStressA[5] * 1000
#         if NumRows > 6: bv = PreStressA[6]
#         if bv == 0: bv == W
#         if NumRows > 7: Ep = PreStressA[7]
#         if Ep == 0: Ep = Es
#         if Pstot > 0:
#             Sigmacp = Pstot / Acp * (Ep - Ec) / Ep
   
#    # Torsion and effective shear force, 8.2.1.2
#     CombinedVT = False
#     Tcr = 0.33 * (RtFc) * Acp ** 2 / Uc
#     Vustar = Vustar * 1000
#     Mstar = Mstar * 1000000
#     Pustar = Pustar * 1000
#     Tustar = Tustar * 1000000.
#     Vustareff = Vustar
#     if Tustar != 0:
#         if Sigmacp > 0:
#             Tcr = Tcr * (1 + Sigmacp / (0.33 * RtFc)) ** 0.5
#         ResA[8] = PhiV * Tcr / 1000000.
#         if  abs(Tustar) > 0.25 * PhiV * Tcr:
#             CombinedVT = True
#             ResA[3] = CombinedVT
#             Uh = 2 * ((W - Covs * 2 - Dias) + (D - Covt - Covb + Dias))
#             A0h = (W - Covs * 2 - Dias) * (D - Covt - Covb + Dias) 
#             A0 = 0.85 * A0h
#             Vustareff = (Vustar ** 2 + (0.9 * Tustar * Uh / (2 * A0)) ** 2) ** 0.5
        
#     ResA[3] = Vustareff/1000.
    
#     if Sign >= 0:
#         d0 = dc - InCells[5] / 2 - InCells[7]
#         Ast = pi * (InCells[5] / 2) ** 2 * InCells[6]
#     else:
#         d0 = dc - InCells[2] / 2 - InCells[4]
#         Ast = pi * (InCells[2] / 2) ** 2 * InCells[3]
    
#     #  8,2.1.3 Vertical component of prestress (Add AS 5100 requirements)
#     if Pv > 0: 
#         Gammap = 0.9 
#     else:
#         Gammap = 1.15

#     # Effective shear depth 8.2.1.9
#     Dv = 0.9 * d0
#     if Dv < 0.72 * D: Dv = 0.72 * D
#     Bv = W - Dias - Covs * 2

#     #  Simplified concrete shear strength 8.2.4.3
#     if UseSimplified:
#         ResA[9] = 36
#         Thetav = ResA[9] * pi / 180
#         if Asv < Asvmin:
#             Kv = 200 / (1000 + 1.3 * Dv)
#             if Code == 1:
#                 if Kv > 0.15: Kv = 0.15
#             else:
#                 if Kv > 0.1: Kv = 0.1
#         else:
#             Kv = 0.15
#     else:
#     # General method 8.2.4.2
#      # Determine epsx
#         Mstarv = abs(Mustar)
#         NStar = -Pustar
#         if Mstarv < (Vustar - Pv) * Dv: Mstarv = (Vustar - Pv) * Dv
#         if CombinedVT:
#             # Use 8.2.4.2.3
#             Epsx = (abs(Mstarv / Dv) + ((abs(Vustar) -Gammap*Pv)**2+(0.9*Tustar*Uh/(2*A0))**2)**0.5 + 0.5 * NStar - Pstot) / (2 * (Es * Ast + Ep * Apst))
#             if Epsx > 0.003: Epsx = 0.003
#             if Epsx < 0:
#                 Epsx = Epsx * (2 * (Es * Ast + Ep * Apst)) / (2 * (Es * Ast + Ep * Apst + Ec * Ac / 2))
#                 if Epsx < -0.0002: Epsx = -0.0002
#         else:
#             # Use 8.2.4.2.2
#             Epsx = (abs(Mstarv / Dv) + abs(Vustar) - Pv + 0.5 * NStar - Pstot) / (2 * (Es * Ast + Ep * Apst))
#             if Epsx > 0.003: Epsx = 0.003
#             if Epsx < 0:
#                 Epsx = (abs(Mstarv / Dv) + abs(Vustar) - Pv + 0.5 * NStar - Pstot) / (2 * (Es * Ast + Ep * Apst + Ec * Ac / 2))
#                 if Epsx < -0.0002: Epsx = -0.0002
#         if Thetamin > 29:
#             if Epsx < Epsxmin: Epsx = Epsxmin
    
#         ResA[19] = Epsx
#      # Find kv and theta 8.2.4.2.1
#         if Asv < Asvmin:
#             Kv = (0.4 / (1 + 1500 * Epsx)) * (1300 / (1000 + Kdg * Dv))
#         else:
#             Kv = (0.4 / (1 + 1500 * Epsx))
#         Thetav = 29 + 7000 * Epsx
#         ResA[9] = Thetav
#         ResA[10] = Epsx
#         Thetav = Thetav * pi / 180
#         ResA[4] = Mstarv / 1000000
#         ResA[12] = Dv
#         ResA[13] = Vustar / 1000
#         ResA[14] = Pustar / 1000
#         ResA[15] = Pstot / 1000
        
#         ResA[16] = Kdg
#         ResA[5] = Tustar / 1000000
#         ResA[17] = Ep
#         ResA[18] = Apst
#         ResA[19] = Fc
#         ResA[20] = Ac

#     ResA[11] = Kv
#     Vuc = Kv * W * Dv * RtFc
#     ResA[0] = PhiV * Vuc * Sign / 1000

#  # ' Check  if shear reo required; 8.2.1.6 
#     if Kmin == 0:
#         Kmin = 0.5
#         if Code == 1:
#             if D < 650:
#                 Kmin = (1000-D)/700
#                 if Kmin > 1.0: Kmin = 1.0
        
            
#     if D >= 750:  
#         Shrreo_req = True
#     else:
#         if Code == 1 and (Vustar/1000 - Gammap * Pv)> Kmin * ResA[0]:
#             Shrreo_req = True
#         elif Code == 2 and Vustar/1000 > Kmin * ResA[0]:
#             Shrreo_req = True
#         elif Tustar > 0.25*PhiV*Tcr/1.0E6:
#             Shrreo_req = True
#         else:
#             Shrreo_req = False

#     ResA[6] = Asvmin
#     if Shrreo_req:
#         ResA[7] = Asv
#     else:
#         if Asv < Asvmin:
#             Asv = 0
            
#     if Asv == 0:
#         PhiVu = ResA[0] * 1000
#         Vus = 0
#     else:
#         Vus = (Asv * fysv * Dv / S) / tan(Thetav)
#     ResA[21] = PhiV * Vus/1000
#     ResA[1] = ResA[21] * Sign
#     PhiVu = (ResA[0] + ResA[1]) * 1000
        
# # Additional longitudinal steel
#     CotTheta = 1 / tan(Thetav)
#     if Pv < 0: 
#         Gammap = 1.15 
#     else: 
#         Gammap = 0.9
#     # if CombinedVT:
#     #     DelFtd = CotTheta * ((abs(Vustar)  - 0.5 * PhiV * Vus - Gammap * Pv) ** 2 + (0.45 * Tustar * Uh / (2 * A0)) ** 2) ** 0.5
#     # else:
#     #     DelFtd = CotTheta * (abs(Vustar)  - 0.5 * PhiV * Vus - Gammap * Pv)
#     if Code == 1:
#         if 0.5 * (abs(Vustar) + PhiV * Vuc - Gammap * Pv) < abs(Vustar) - Gammap * Pv :
#             DelFtd = CotTheta * 0.5 * (abs(Vustar) + PhiV * Vuc - Gammap * Pv)
#         else:
#             DelFtd = CotTheta * (abs(Vustar) - Gammap * Pv)

#         if CombinedVT : DelFtd = DelFtd + 0.5 * Tustar * Uh * 0.92 / (2 * A0) * CotTheta
#     else:
#         DelFtd = (abs(Vustar) - 0.5 * PhiV * Vus - Gammap * Pv)
#         if DelFtd < 0 : DelFtd = 0
#         if CombinedVT : DelFtd = (DelFtd ** 2 + (0.45 * Tustar * Uh / (2 * A0)) ** 2) ** 0.5
#         DelFtd = DelFtd * CotTheta
#     if DelFtd < 0 : DelFtd = 0

#     Fm =  abs(Mustar) / Dv
#     Ft = DelFtd + Fm

#     ResA[23] = Ft / 1000
#     Ftmax = (Ast * Fst + Pstot)
#     # if Ftmax < Ft: 
#     #     Vuc = (Ftmax - Fm) / CotTheta - PhiV * Vus / 2
#     #     PhiVu = PhiV * (Vuc + Vus)  #PhiVu * (Ftmax - Fm) / (ResA2[23, 1))
#     #     DelFtd = CotTheta * (PhiVu - 0.5 * PhiV * Vus )
    
#     ResA[22] = DelFtd / 1000
#     ResA[23] = (DelFtd + Fm) / 1000
#     ResA[24] = Ftmax/1000
#     PhiVu = (Vuc + Vus) * PhiV * Sign

# # Web crushing limit 8.2.3.3
#     #cot(alphav) assumed = 0
#     if Code == 1 or Transfer == False:
#         Vumax = 0.55 * (Fc * W * Dv * (CotTheta / (1 + CotTheta ** 2))) + Pv
#     else:
#         Vumax = 0.55 * (0.9 * Fc * W * Dv * (CotTheta / (1 + CotTheta ** 2))) + Pv
    
#     ResA[25] = Vumax/1000
#     if Vumax * PhiV < PhiVu: PhiVu = Vumax * PhiV
#     ResA[27] = Vustar / 1000
#     if CombinedVT:
#         if Code == 1:
#             Vustar = W * Dv  * ((Vustar / (W * Dv)) ** 2 + (Tustar * Uh / (1.7 * A0h ** 2)) ** 2) ** 0.5
#             ResA[29] = Uh
#             ResA[30] = A0h
#             PhiTus = PhiV * A0 * Asv * fysv / S * CotTheta    
#             ResA[31] = PhiTus/1.E6
#             ResA[32] = A0
#             ResA[33] = A0h

#         else:
#             Vustar = W * Dv  * ((((Vustar - Pv) / (W * Dv)) ** 2 + (Tustar * Uh / (1.7 * A0h ** 2))) ** 2) ** 0.5
        
#     ResA[26] = Vustar
#     ResA[28] = Tustar/1.E6

    

#     ResA[1] = PhiV * Vus * Sign / 1000
#     ResA[2] = PhiVu/1000
#     ResA[0] = ResA[2] - ResA[1]
#     return ResA

def ShearCapOld(InCells, ShearReo, dc, Pu, Sign, Offs2):
#     Dim W As Double, PhiV As Double, d0 As Double, Ast As Double
#     Dim Fc As Double, Beta1 As Double, Beta2 As Double, Beta3 As Double
#     Dim Asv As Double
#     Dim Vuc As Double, Vus As Double

    PhiV = 0.7

    W = InCells[0]
    Fc = InCells[8]

    Dias = ShearReo[0]
    Nums = ShearReo[1]
    S = ShearReo[2]
    fysv = ShearReo[3]


    if Sign >= 0:
        d0 = dc - InCells[5] / 2 - InCells[7]
        Ast = np.pi * (InCells[5] / 2) ** 2 * InCells[6]
    else:
        d0 = dc - InCells[2] / 2 - InCells[4]
        Ast = np.pi * (InCells[2] / 2) ** 2 * InCells[3]

    Beta1 = 1.1 * (1.6 - d0 / 1000)
    if Beta1 < 1.1: Beta1 = 1.1

    if Pu < 0:
        Beta2 = 1 + (Pu * 1000) / (3.5 * W * dc)
        if Beta2 < 0: Beta2 = 0
    else:
        Beta2 = 1 + (Pu * 1000) / (14 * W * dc)
    
    Beta3 = Offs2

    Vuc = Beta1 * Beta2 * Beta3 * W * d0 * ((Ast * Fc) / (W * d0)) ** (1 / 3)

    Asv = Nums * (Dias / 2) ** 2 * np.pi

    if Asv == 0:
        return Vuc * PhiV * Sign / 1000
    else:
        Vus = Asv * fysv * d0 / S
        return (Vuc + Vus) * PhiV * Sign / 1000

@xl_func
def SBFact(Fc, SBType = 0):
# Eurocode 2 factors for rectangular (0), triangular (1) or parabolic (2) stress block
#Dim SBFA(1 To 8, 1 To 1), EC2Fact, Alpha2 As Double, G As Double
    SBFA = np.zeros(8)
    EC2Fact = EC2Props(Fc, 28)
    Alpha2 = 0.9
    if SBType == 0:
        if Fc <= 50:
            G = 0.8
        else:
            G = 0.8 - (Fc - 50) / 400
            Alpha2 = Alpha2 * (1 - (Fc - 50) / 200)
        SBFA[0] = EC2Fact[9] / 1000
        SBFA[1] = SBFA[0] * (1 - G)
        SBFA[2] = 0
        
        SBFA[4] = Fc * Alpha2
        SBFA[5] = G
    
    elif SBType == 1:
        SBFA[0] = EC2Fact[9] / 1000
        SBFA[1] = EC2Fact[8] / 1000
        SBFA[2] = 1
        
        SBFA[4] = Fc * Alpha2
        SBFA[5] = (SBFA[0] - SBFA[1]) / SBFA[0]
    elif SBType > 1:
        SBFA[0] = EC2Fact[6] / 1000
        SBFA[1] = EC2Fact[5] / 1000
        SBFA[2] = EC2Fact[7]
        
        SBFA[4] = Fc * Alpha2
        SBFA[5] = (SBFA[0] - SBFA[1]) / SBFA[0]
    return SBFA

@xl_func
@xl_return('numpy_column')
def SBFact3600(Fc, SBType = 1, SectType = 0):
# AS3600 factors for rectangular, 2018 (1), rectangular, 2026 draft (2) or 2026 draft parabolic (3) stress block
#Dim SectType = 1 for circular section, 2 for other section reducing towards compression face, 0 for all others
    SBFA = np.zeros(8)
    ConcProps = np.zeros((4,9))
    ConcProps[0,:] = np.array([20, 25, 32, 40, 50, 65, 80, 100, 120])
    ConcProps[1,:] = np.array([25, 31, 39, 48, 59, 75, 91, 110, 128])
    ConcProps[2,:] = np.array([22, 28, 35, 43, 53, 68, 82, 99, 115])
    ConcProps[3,:] = np.array([24000, 26700, 30100, 32800, 34800, 37400, 39600, 42200, 44000])
    match Fc:
        case n if n <= 20:
            Ec = ConcProps[3,0]
        case n if n <= 25:
            Ec = ConcProps[3,1] 
        case n if n <= 32:
            Ec = ConcProps[3,2]
        case n if n <= 40:
            Ec = ConcProps[3,3]
        case n if n <= 50:
            Ec = ConcProps[3,4]
        case n if n <= 65:
            Ec = ConcProps[3,5]
        case n if n <= 80:
            Ec = ConcProps[3,6]
        case n if n <= 100:
            Ec = ConcProps[3,7]
        case _:
            Ec = ConcProps[3,8] 
    if SBType <= 2:
        Alpha2 = 0.85 - 0.0015*Fc
        if Alpha2 < 0.67: Alpha2 = 0.67
        if SectType == 1:
            Alpha2 *= 0.95
        elif SectType == 2:
            Alpha2 *= 0.9
        G = 0.97 - 0.0025*Fc
        if G < 0.67: G = 0.67
        SBFA[0] = Alpha2
        SBFA[1] = G
        SBFA[2] =  Fc * Alpha2
        if SBType == 1:
            Epsmax = 0.003
        else: 
            Epsmax = 0.0035
        SBFA[3] = Epsmax

    elif SBType == 3:
        Alpha3 = 0.87 - 0.0011*Fc
        if Alpha3 < 0.71: Alpha3 = 0.71

        SBFA[0] = Alpha3
        SBFA[2] =  Fc * Alpha3
        Epsmax = 0.0035
        Eps0 = (4.11*Fc**0.75)/Ec
        if Eps0 < 0.002: Eps0 = 0.002
        G = (1 - Eps0/Epsmax)
        SBFA[1] = G
        Esec = Alpha3 * Fc / Eps0
        kappa = 1.05*Ec/Esec
        SBFA[3] = Epsmax
        SBFA[4] = Eps0
        SBFA[5] = Esec
        SBFA[6] = kappa

    return SBFA

@xl_func
@xl_return('numpy_array<var>')
def EC2Props(Fck, AgeDays, Out = 0, CType = 0):
    # Dim Fcm As Double, fctm As Double, Ecm As Double, Epsc1 As Double, Epscu1 As Double
    # Dim Epsc2 As Double, Epscu2 As Double, n As Double, Epsc3 As Double, Epscu3 As Double, Fcm_t As Double, Fctm_t As Double, Ecm_t As Double
    # Dim S As Double, Betacc As Double, ResA(1 To 13, 1 To 1) As Double, ResTexta(1 To 13, 1 To 1) As String
                                        
    Ecm = 0. 
    Epsc1 = 0.
    Epscu1 = 0.
    Epsc2 = 0.
    Epscu2 = 0.
    n = 0.
    Epsc3 = 0.
    Epscu3 = 0.
    Fcm_t = 0.
    Fctm_t = 0.
    Ecm_t = 0.
    Out = int(Out)
    if Out >= 0:
        Fcm = Fck + 8
                                        
        if Fck <= 50:
            fctm = 0.3 * Fck ** (2 / 3)
        else:
            fctm = 2.12 * log(1 + (Fcm / 10))

                                        
                                        
        if Out == 0 or Out == 3 or Out == 13:
            Ecm = 22 * (Fcm / 10) ** 0.3
                                        
        if Out == 0 or Out == 4:
            Epsc1 = 0.7 * Fcm ** 0.31
            if Epsc1 > 2.8: Epsc1 = 2.8
                                        
        if Out == 0 or Out == 5:
            if Fck <= 50:
                Epscu1 = 3.5
            else:
                Epscu1 = 2.8 + 27 * ((98 - Fcm) / 100) ** 4
                if Epscu1 < 2.8: Epscu1 = 2.8
                                        
        if Out == 0 or Out == 6:
            if Fck <= 50:
                Epsc2 = 2
            else:
                Epsc2 = 2. + 0.085 * (Fck - 50) ** 0.53
                                        
        if Out == 0 or Out == 7:
            if Fck <= 50:
                Epscu2 = 3.5
            else:
                Epscu2 = 2.6 + 35 * ((90 - Fck) / 100) ** 4
                                        
        if Out == 0 or Out == 8:
            if Fck <= 50:
                n = 2.
            else:
                n = 1.4 + 23.4 * ((90 - Fck) / 100) ** 4
                                        
        if Out == 0 or Out == 9:
            if Fck <= 50:
                Epsc3 = 1.75
            else:
                Epsc3 = 1.75 + 0.55 * ((Fck - 50) / 40)
                                        
        if Out == 0 or Out == 10:
            if Fck <= 50:
                Epscu3 = 3.5
            else:
                Epscu3 = 2.6 + 35 * ((90 - Fck) / 100) ** 4
                                        
        if Out == 0 or Out == 11 or Out == 12 or Out == 13:
                                        
            if CType == 0:
                S = 0.25
            elif CType == -1: 
                S = 0.38
            elif CType == 1: 
                S = 0.2
            else:
                return "Invalid ctype"
            
            if not isinstance(AgeDays, (int, float)):
                AgeDays = 1
            if AgeDays < 1:
                AgeDays = 1
            Betacc = exp(S * (1 - (28 / AgeDays) ** (1 / 2)))
                                        
            Fcm_t = Betacc * Fcm
                                        
            Fctm_t = Betacc * fctm
                                        
            if AgeDays >= 28: Fctm_t = Betacc ** (2 / 3) * fctm
                                        
            Ecm_t = (Fcm_t / Fcm) ** 0.3 * Ecm
                                        
        if Out < 0 or Out > 13:
            return "Invalid Out index"
                                        
                                        
    if Out == -1:
        ResTexta = np.empty(13, dtype = '<U6')
        ResTexta[0] = "Fcm"
        ResTexta[1] = "fctm"
        ResTexta[2] = "Ecm"
        ResTexta[3] = "Epsc1"
        ResTexta[4] = "Epscu1"
        ResTexta[5] = "Epsc2"
        ResTexta[6] = "Epscu2"
        ResTexta[7] = "n"
        ResTexta[8] = "Epsc3"
        ResTexta[9] = "Epscu3"
        ResTexta[10] = "Fcm_t"
        ResTexta[11] = "Fctm_t"
        ResTexta[12] = "Ecm_t"
        return ResTexta
                                        
                                        
    else:
        ResA = np.zeros(13)
        ResA[0] = Fcm
        ResA[1] = fctm
        ResA[2] = Ecm
        ResA[3] = Epsc1
        ResA[4] = Epscu1
        ResA[5] = Epsc2
        ResA[6] = Epscu2
        ResA[7] = n
        ResA[8] = Epsc3
        ResA[9] = Epscu3
        ResA[10] = Fcm_t
        ResA[11] = Fctm_t
        ResA[12] = Ecm_t
        
    if Out == 0:    
        return ResA
    else:
        return np.array([ResA[Out - 1]])
    
@xl_func
@xl_return('numpy_array<var>')
def ParabFactF(Code, Fc, CodeVer = 1):
    SBFA = np.zeros(8)

    res = Parabfact(Code, Fc, SBFA, CodeVer)
    return SBFA


def Parabfact(Code, Fc, SBFA = [], CodeVer = 1):

    DcFact = 0.
    R = 0.
    G = 0.
    Epscu = 0.
    Alpha1 = 0.
    Epscm = 0.
    n = 0.
    GammaT = 0.
    if Code < 3 or Code == 8 or Code == 14:
        # ' Alpha1 = concrete stress reduction factor for squash load
        # ' R = concrete stress reduction factor for NA within section
        # ' G = stress block depth factor
        Epscu = 0.003
        Alpha1 = 0.85
        if Fc > 50: Alpha1 = 1 - 0.003 * Fc
        if Alpha1 < 0.72: Alpha1 = 0.72

        if Code == 1:
        # Codever: 1=2018, 2 = 2026 draft, rectangular stress block, 3 = 2026 draft, parabolic stress block
            if CodeVer > 1: Epscu = 0.0035
            if CodeVer >= 3:
                # Equivalent factors for parabolic stress block
                match Fc:
                    case 20: Ec = 24000
                    case 25: Ec = 26700
                    case 32: Ec = 30100
                    case 40: Ec = 32800
                    case 50: Ec = 34800
                    case 65: Ec = 37400
                    case 80: Ec = 39600
                    case 100: Ec = 42200
                    case 120: Ec = 44400
                    case _: Ec = 30000
                alpha3 = 0.87 - 0.0011 * Fc
                if alpha3 < 0.71: alpha3 = 0.71
                eps0 = 4.11 * (Fc** 0.75) / Ec 
                Esec = alpha3 * Fc / eps0
                k = 1.05 * Ec / Esec
                # eta = Epscu / eps0
                if CodeVer == 4:
                    GammaT = eps0 / Epscu
                    GammaB = 1 - GammaT
                    kfp = GammaT * 2/3
                    kfr = GammaB
                    kft = (kfp + kfr)
                    kmp = kfp * GammaT * 5/8
                    kmr = kfr * (GammaT + GammaB/2)
                    kla = (kmp + kmr) / (kft)
                    G = (1 - kla) * 2.
                    R = alpha3 * kft/G
                elif CodeVer == 3:
                    R, G = EquivStressBlock(Fc, 1, 3)
            else:
                R = 0.85 - 0.0015 * Fc
                if R < 0.67: R = 0.67
                G = 0.97 - 0.0025 * Fc
                if G < 0.67: G = 0.67
        
        elif Code == 2:
            R = 1 - 0.003 * Fc
            if R > 0.85: R = 0.85
            if R < 0.67: R = 0.67
            G = 1.05 - 0.007 * Fc
            if G > 0.85: G = 0.85
            if G < 0.67: G = 0.67

        elif Code == 8 or Code == 14:
            R = 0.85
            if Fc < 28: 
                max2 = 0 
            else: 
                max2 = 0.007 * (Fc - 28)
            if max2 > 0.2: 
                G = 0.65 
            else:
                G = 0.85 - max2
        
        DcFact = 1 - G / 2
    elif Code == 4:
        G = 1#
        Epscm = 0.000244 * (Fc / 1.5) ** 0.5
        Epscu = 0.0035
        R = 0.67 / 1.5
        MaxStress = Fc * R
        Alpha2 = 0.67
        Ec0 = (5500 * (Fc / 1.5) ** 0.5)
        PFact = 11287313.43
        PRect = (Epscu - Epscm) / Epscu
        MRect = PRect * (1 - PRect / 2)
        PParab = ((Ec0 * Epscm ** 2 / 2 - PFact * Epscm ** 3 / 3)) / (MaxStress * Epscu)
        MParab = ((Ec0 * Epscm ** 3 / 3 - PFact * Epscm ** 4 / 4)) / (MaxStress * Epscu ** 2)


        XFact = 2 * (1 - ((MRect + MParab) / (PRect + PParab)))
        G = XFact
        R = 0.67 * (PRect + PParab) / (XFact)
        DcFact = 1 - G / 2

    elif Code == 7:
        Alpha1 = 0.85
        Epscu = 0.003
        G = 0.85
        R = 0.85
        if Fc > 28:
            G = G - 0.05 * (Fc - 28) / 7
            if G < 0.65: G = 0.65
        DcFact = 1 - G / 2

    elif Code == 9 or Code == 10 or Code == 3:
        Alpha1 = 0.85
        if Fc > 50: Alpha1 = 1 - 0.003 * Fc
        if Alpha1 < 0.72: Alpha1 = 0.72

        R = 0.9
        if Fc <= 50:
            Epscu = 0.0035
            Epscm = 0.002
            n = 2
        else:
            if Fc < 90:
                Epscu = 0.0026 + 0.035 * ((90 - Fc) / 100) ** 4
                n = 1.4 + 23.4 * ((90 - Fc) / 100) ** 4
            else:
                Epscu = 0.0026
                n = 1.4
        
            Epscm = 0.002 + 0.000085 * (Fc - 50) ** 0.53
            if Epscm > 0.0026: Epscm = 0.0026

        GammaT = (Epscu - Epscm) / Epscu
        GammaB = 1 - GammaT
        G = GammaT + GammaB * (n / (n + 1))

        LATop = 1 - GammaT / 2
        LABot = GammaB * ((n + 3) / (2 * (n + 2)))  #  ' revised 6/01/11 - check
        DcFact = (GammaT * LATop + (G - GammaT) * LABot) / G

        if Code == 10: # or Code = EC2:
            G2 = (1 - DcFact) * 2    # G * DcFact / 0.5
            R = 0.9 * G / G2
            G = G2
        
        if Code == 3: 
            Epscu = 0.0035
            if Fc > 50: Epscu = 0.0026 + 0.035 * ((90 - Fc) / 100) ** 4
            Gamma = 0.8
            if Fc > 50: Gamma = 0.8 - (Fc - 50) / 400
            R = 1.
            if Fc > 50: R = 1. - (Fc - 50) / 200
            R = R * 1.0 / 1.5

    if type(SBFA) == np.ndarray:
        SBFA[0] = Epscu
        SBFA[1] = Epscm
        SBFA[2] = n
        SBFA[3] = GammaT
        SBFA[4] = Fc * R
        SBFA[5] = G
        SBFA[6] = DcFact
        if Code == 1 and CodeVer == 3:
            SBFA[7] = k
    
    return Epscu, Alpha1, R, G, n

# Function StressStrain(Fc As Double, Optional Code As Long = 1, Optional StrainA, Optional Factors)
# ' StrainA is an optional single column range or single column array of strain values
# ' if StrainA is provided function will return the stress for each input strain
# ' if StrainA is missing function will return equivalent rectangular stress block parameters: depth factor and stress factor
# ' Codes:
# ' 3 EC2
# ' 4 BS5400
#     Dim NumRows As Long, CalcBlock As Boolean, Eps1 As Double, Eps2 As Double, Rfm As Double, Rfc As Double, e0 As Double
#     Dim StressA() As Double, MaxStress As Double, SBFA(1 To 7, 1 To 1) As Double, SBRtn As Double, i As Long, n As Double
#     Dim PFact As Double, PRect As Double, MRect As Double, PParab As Double, MParab As Double, XFact As Double

#     if IsMissing(StrainA) = False:
#         CalcBlock = False
#         if TypeName(StrainA) = "Range": StrainA = StrainA.Value2
#    else:
#         CalcBlock = True
#     End if


#     if IsMissing(Factors) = False:
#         if TypeName(Factors) = "Range": Factors = Factors.Value2
#         Eps1 = Factors(1, 1)
#         Eps2 = Factors(2, 1)
#         Rfm = Factors(3, 1)
#         Rfc = Factors(4, 1)
#         e0 = Factors(5, 1)
#         PFact = Factors(6, 1)
#    else:
#         ' default factors
#         Select Case Code

#         Case 3
#             Parabfact AS3600_Parabolic, Fc, SBFA
#             Rfm = 1.5
#             Eps1 = SBFA(2, 1)
#             Eps2 = SBFA(1, 1)
#             n = SBFA(3, 1)
#             Rfc = SBFA(5, 1) / Fc
#             ' E0 = 5500 * (fc / RFm) ** 0.5

#         Case 4
#             Rfm = 1.5
#             Eps1 = 0.000244 * (Fc / Rfm) ** 0.5
#             Eps2 = 0.0035
#             Rfc = 0.67
#             e0 = 5500 * (Fc / Rfm) ** 0.5
#             PFact = 11287313.43


#         Caseelse:
#             GoTo InvCode
#         End Select
#     End if
#     MaxStress = Fc * Rfc / Rfm
#     if CalcBlock = False:
#         NumRows = UBound(StrainA)
#         ReDim StressA(1 To NumRows, 1 To 1)

#         For i = 1 To NumRows
#             if StrainA(i, 1) > Eps2:
#                 StressA(i, 1) = 0
#             elif: StrainA(i, 1) >= Eps1:
#                 StressA(i, 1) = MaxStress
#            else:
#                 Select Case Code

#                 Case 3
#                     StressA(i, 1) = MaxStress * (1 - (1 - (StrainA(i, 1)) / Eps1) ** n)
#                 Case 4

#                     StressA(i, 1) = e0 * StrainA(i, 1) - PFact * StrainA(i, 1) ** 2

#                 Caseelse:
#                     GoTo InvCode
#                 End Select
#             End if
#         Next i


#    else:
#         ' Find force and moment per unit width, and equivalent rectangular stress block parameters
#         ReDim StressA(1 To 2, 1 To 1)
#         PRect = (Eps2 - Eps1) / Eps2
#         MRect = PRect * (1 - PRect / 2)
#         Select Case Code
#         Case 3
#             PParab = Eps1 * (n / (n + 1)) / Eps2
#             MParab = PParab * Eps1 * ((n + 1) / (2 * n + 1)) / Eps2


#         Case 4
#             PParab = ((e0 * Eps1 ** 2 / 2 - PFact * Eps1 ** 3 / 3)) / (MaxStress * Eps2)
#             MParab = ((e0 * Eps1 ** 3 / 3 - PFact * Eps1 ** 4 / 4)) / (MaxStress * Eps2 ** 2)


#         Caseelse:
#             GoTo InvCode
#         End Select
#         XFact = 2 * (1 - ((MRect + MParab) / (PRect + PParab)))
#         StressA(2, 1) = XFact
#         StressA(1, 1) = Rfc * (PRect + PParab) / (XFact)

#     End if
#     StressStrain = StressA
#     Exit Function
# InvCode:
#     StressStrain = "Invalid Code"

# End Function

@xl_func
@xl_arg('Xsec', 'numpy_column<var>')
@xl_arg('Le', 'float')
@xl_arg('G', 'float')
@xl_arg('Q', 'float')
@xl_arg('Out1', 'int')
@xl_arg('Out2', 'int')
@xl_arg('MomRatio', 'float')
@xl_arg('Braced', 'bool')
@xl_arg('Ecc', 'float')
@xl_return('numpy_array<var>')
def py_MaxAx(Xsec, Le, G, Q, Out1 = 1, Out2 = 0, MomRatio = -1, Braced = False, Ecc = 0.):

    ResA = np.zeros((7, 2), dtype = object)
    RG = 0.3 * Xsec[1] / 1000
    SRatio = Le / RG
    NStar = G + Q

    Km = 0.6 - 0.4 * MomRatio
    if Km < 0.4: Km = 0.4

    Pin = np.array([0.0])
    UMomRes = py_Umom(Xsec, Pin, 8)
    Mub = UMomRes[8, 0]
    PhiNu0 = UMomRes[9, 0]
    ResA[0, 0] = Mub
    if Braced == True:
        MaxSRatio = 0.0
        if Out1 == 1:
            if NStar > 0:
                if NStar / PhiNu0 >= 0.15:
                    if 2.5 * NStar / PhiNu0 < 2.25: 
                        Alphac = (2.25 - 2.5 * NStar / PhiNu0) ** 0.5
                    else: 
                        Alphac = 0
                else:
                    Alphac = (1 / (3.5 * NStar / PhiNu0)) ** 0.5
            
                MaxSRatio = Alphac * (38 - Xsec[8] / 15) * (1 + MomRatio)
            
        if MaxSRatio < 25: MaxSRatio = 25
    else:
        MaxSRatio = 22

    ResA[2, 0] = SRatio
    ResA[3, 0] = 1
    d_0 = (Xsec[1] - Xsec[5] / 2 - Xsec[7]) / 1000
    if NStar != 0: 
        Betad = G / NStar
    else: 
        Betad = 1
    if SRatio <= 40 and Ecc * 1000 / Xsec[1] >= 2: Betad = 0

    if Le > 0: 
        Nc = (np.pi ** 2 / Le ** 2) * (182 * d_0 * 0.6 * Mub) / (1 + Betad)
        ResA[1, 0] = Nc
    else: 
        Nc = 0
        ResA[1, 0] = ""
    

    if Out1 == 1:
        if SRatio <= MaxSRatio or Le == 0:
            DeltaB = 1
        else:
            DeltaB = Km / (1 - (NStar) / Nc)
            if DeltaB < 0:
                ResA[0, 0] = "N* > buckling load"
                ResA[1, 0] = Nc
                ResA[3, 0] = ""
                ResA[4, 0] = ""
                ResA[5, 0] = ""
                return ResA

            if DeltaB < 1: DeltaB = 1
            ResA[3, 0] = DeltaB
    
    MaxN1 = PhiNu0 * 0.999
    if PhiNu0 > Nc and Nc > 0: MaxN1 = Nc * 0.999

    if Out1 > 1:
        NumXsecRows = Xsec.shape[0]
        Xsec2 = np.zeros((NumXsecRows, 2), dtype = object)
        Xsec2[:,0] = Xsec[:]
        if Ecc < 0.05 * Xsec[1] / 1000: Ecc = 0.05 * Xsec[1] / 1000
        Xsec2[0,1] = Le
        Xsec2[1,1] = Betad
        Xsec2[2,1] = MomRatio
        Xsec2[3,1] = Braced
        Xsec2[4,1] = Ecc
        Xsec2[5,1] = Km

        MaxN2 = sopt.brentq(MomLim, 0, MaxN1, args = Xsec2)

        if Nc != "": 
            ResA[3, 0] = Km / (1 - MaxN2 / Nc)
        else: 
            ResA[3, 0] = 1

        if ResA[3, 0] < 1: ResA[3, 0] = 1
        ResA[4, 0] = ResA[3, 0] * MaxN2 * Ecc
        ResA[5, 0] = MaxN2
        ResA[6, 0] = MaxN2 * 1000 / (Xsec[0] * Xsec[1])
    
    else:
        ResA[4, 0] = ResA[3, 0] * NStar * Ecc
        ResA[5, 0] = ""
        ResA[6, 0] = ""
    
    if Out1 > 2:
        Ninc = MaxN2 / (Out1 - 1)
        NStar = Ninc
        ResA = np.zeros((Out1, 2), dtype = object)
        for i in range(1, Out1):
            G = NStar * Betad
            Q = NStar - G
            
            LCMom = py_MaxAx(Xsec, Le, G, Q, 1, 0, MomRatio, Braced, Ecc)[4, 0]
            ResA[i, 0] = NStar
            ResA[i, 1] = LCMom
            NStar = NStar + Ninc
    
    if Out2 > 0:
        return np.array([ResA[Out2-1, 0]])
    else:
        return ResA


def MomLim(Ax, Xsec):
# Dim PhiMu, MuE As Double, DeltaB As Double, AxA(1 To 1, 1 To 1) As Double
# Dim Lc As Double, G As Double, Q As Double, MomRatio As Double, Braced As Boolean, Ecc As Double, Km As Double
# if TypeName(Xsec) = "Range": Xsec = Xsec.Value2
    AxA = np.array([Ax])
    Xsec0 = Xsec[:,0]
    PhiMu = py_Umom(Xsec0, AxA, 2, 4)[0,0]
    Lc = Xsec[0, 1]
    G = Ax * Xsec[1,1]
    Q = Ax - G
    MomRatio = Xsec[2,1]
    Braced = Xsec[3,1]
    Ecc = Xsec[4,1]
    Km = Xsec[5,1]

    DeltaB = py_MaxAx(Xsec0, Lc, G, Q, 1, 0, MomRatio, Braced, Ecc)[3,0]
    MuE = Ax * Ecc * 1 * DeltaB
    return PhiMu - MuE


@xl_func
@xl_arg('InCells', 'numpy_column<var>')
@xl_arg('PRange', 'numpy_column')
@xl_arg('NSteps', 'int')
@xl_arg('Code', 'int')
@xl_arg('CompFace', 'int')
@xl_arg('AxLoadA', 'numpy_column')
@xl_return('numpy_array')
def RCInteract(InCells, PRange = [], NSteps = 20, Muin = [], Code = 1, CompFace = 1, AxLoadA = [], Confinement = -1):
# ' Confinement options (applied to AS 3600 and AS 5100-2017, Code = 1 only)
# ' -1: include compression steel for all loads
# '  0: ignore compression steel for all loads
# '  1: include compression steel where N* <= 0.5Phi.Nu
# '  2: apply AS 3600 limitations for standard confinement to Cl. 10.7.3
# '  3: special confinement to Cl. 10.7.3

# Dim Pumin As Double, PuMax As Double, PuStep As Double, PInc As Double, PMRes() As Double, IntRes
# Dim PStart As Double, PEnd As Double, i As Long, j As Long, Puin(), MRes, StepRes As Boolean
# Dim NumAx As Long, XA(), YA() As Double, NumComp As Double
# Dim AxLim2_1 As Double, AxLim2_2 As Double, Phi As Double, Ag As Double, Fc As Double, NumAx1 As Long, NumAx2 As Long
# Dim MRes1, MRes2, Ax1Row As Long, Ax2Row As Long, Moff As Long, UsePF As Boolean

    PuStep = 0
    if Code > 2 and Code < 7: 
        UsePF = True
    else: 
        UsePF = False

    Fc = InCells[8]

    if UsePF:
        # IntRes = UmomPF(InCells, 100, 7, , Code)
        # Pumin = IntRes[8] * 0.999
        # PuMax = IntRes[9] * 0.999
        pass
    else:
        pu = np.array([100])
        IntRes = py_Umom(InCells, pu, 10, Code = Code)
        Pumin = IntRes[8] * 0.999
        PuMax = IntRes[9] * 0.999

    StepRes = False
    if Code < 2:
        Puin = np.array([0])
        Muin = np.array([1000])
        if (Confinement == 0 or Confinement == 1):
            if CompFace == 1:
                NumComp = InCells[3]
                InCells[3] = 0
                IntRes = py_Umom(InCells, Puin, 10, Muin = Muin, Code = Code)
                InCells[3] = NumComp
            else:
                NumComp = InCells[6]
                InCells[6] = 0
                IntRes = py_Umom(InCells, Puin, 10, Muin = -Muin, Code = Code)
                InCells[6] = NumComp
            
            PuMax = IntRes[9] * 0.999
        
        if Fc >= 65 and Confinement == 2: StepRes = True

    if StepRes:
        Phi = 0.6
        Ag = InCells[0] * InCells[1]
        AxLim2_1 = Phi * 0.3 * Ag * Fc / 1000
        AxLim2_2 = PuMax * 0.75
        PuMax = AxLim2_2


    if type(PRange) == list:
        PStart = 0 #Pumin
        PEnd = PuMax
    else:
        PStart = PRange[0]
        PEnd = PRange[1]
        if PStart < Pumin: PStart = Pumin
        if PEnd > PuMax: PEnd = PuMax

    if StepRes: PuStep = AxLim2_1
    if PuStep > PEnd: StepRes = False

    if StepRes:
        PMRes = np.zeros((NSteps + 3, 3))
        Puin = np.zeros(NSteps + 3)
    else:
        PMRes = np.zeros((NSteps + 1, 3))
        Puin = np.zeros(NSteps + 1)

    PInc = (PEnd - PStart) / NSteps

    Puin[0] = PStart
    for i in range(1, NSteps + 1):
        Puin[i] = Puin[i-1] + PInc

    if StepRes:
        for i in range(NSteps + 2, 3, -1):
            if Puin[i - 2] > PuStep:
                Puin[i] = Puin[i-2]
        else:
                Puin[i] = PuStep
                Puin[i-1] = PuStep
                pass
        NSteps = NSteps + 2

    if type(Muin) == list:
        nrows = Puin.shape[0]
        Muin = np.zeros(nrows)
        if CompFace == 1: 
            Mu = 1000
        else: 
            Mu = -1000
        Muin[:] = Mu

    if UsePF:
        MRes = py_UmomPF(InCells, Puin, 2, 4, Code = Code)
    else:
        MRes = py_Umom(InCells, Puin, 2, 4, Muin, Code = Code)

    PMRes[:, 0] = Puin[:]
    PMRes[:, 1] = MRes[:,0]

    i = 0
    if Code < 2:
        if Confinement >= 0:
            if Confinement < 2:
                if CompFace == 1: 
                    InCells[3] = 0
                else: 
                    InCells[6] = 0
                MRes = py_Umom(InCells, Puin, 2, 4, Muin, Code = Code)

                for i in range(0, NSteps + 1):
                    if Confinement == 0:
                        PMRes[i, 2] = MRes[i]
                    else:
                        PMRes[i, 2] = PMRes[i, 1]
                    
                        j = i * 2 + 1
                        if j < NSteps + 1:
                            if  abs(PMRes[j, 1]) <  abs(PMRes[i, 1]):
                                PMRes[i, 2] = PMRes[j, 1]
                                if PMRes[i, 2] < MRes[i]:
                                    PMRes[i, 2] = MRes[i]
                                    pass
                        else:
                            pass
                    
            elif Confinement == 2:
                if Fc > 50:
                    PMRes[0, 2] = PMRes[0, 1]
                    if PMRes[0, 0] > AxLim2_1:
                        PMRes[0, 2] = PMRes[0, 1] * 0.6
                    elif PMRes[0, 0] > AxLim2_2:
                        PMRes[0, 2] = 0
            
                    for i in range (1, NSteps + 1):
                        PMRes[i, 2] = PMRes[1, 1]
                        if PMRes[i-1, 0] >= AxLim2_1:
                            PMRes[i, 2] = PMRes[i, 1] * 0.6
                        elif PMRes[i, 0] > AxLim2_2:
                            PMRes[i, 2] = 0

        if i < NSteps + 1:
            for j in range(i, NSteps + 1):
                PMRes[j, 2] = MRes[j]
        i = j

    if i < NSteps + 1:
        for j in range(i, NSteps + 1):
            PMRes[j, 2] = PMRes[j, 1]
    i = j


    if type(AxLoadA) != np.ndarray:
        return PMRes
    else:
    # Return moment capacity for listed axial loads
        if Code == 1: 
            Moff = 2
        else: 
            Moff = 1
        NumAx = PMRes.shape[0]
        if NumAx < 20: NumAx = 20
        if Code != 1 or (Confinement != 2 or AxLim2_1 == 0):
            
            XA = np.zeros(NumAx)
            YA = np.zeros(NumAx)
            XA[:] = PMRes[:, 0]
            YA[:] = PMRes[:, Moff]
            MRes =  py_CubicSpline(XA, YA, AxLoadA)
            #MRes = CSplineA(XA, YA, AxLoadA, 1, , , , False)
            for i in range(0, MRes.shape[0]):
                if AxLoadA[i] > PuMax: MRes[i] = 0
            return MRes
        else:
        # Apply separate CSpline for axload above and below AxLim2_1
        # Cout number of rows in PMRes where axial load is above and below AxLim2_1
            for i in range(0, NumAx):
                if PMRes[i, 0] <= AxLim2_1:
                    NumAx1 = NumAx1 + 1
                elif PMRes[i, 0] <= AxLim2_2:
                    NumAx2 = NumAx2 + 1
                else:
                    pass
            if NumAx2 > 0:
                NumAx1 = NumAx1 - 1
                NumAx2 = NumAx2 + 1
            
            XA = np.zeros(NumAx1)
            YA = np.zeros(NumAx1)
            
            XA[:] = PMRes[:, 0]
            YA[:] = PMRes[:, 2]
            MRes1 =  py_CubicSpline(XA, YA, AxLoadA)
            #MRes1 = CSplineA(XA, YA, AxLoadA, 1, , , , False)
            XA = np.zeros(NumAx2)
            YA = np.zeros(NumAx2)
        
            XA[:] = PMRes[NumAx1: NumAx1 + NumAx2, 0]
            YA[:] = PMRes[NumAx1: NumAx1 + NumAx2, 2]
            MRes2 =  py_CubicSpline(XA, YA, AxLoadA)
            #MRes2 = CSplineA(XA, YA, AxLoadA, 1, , , , False)
            NumAx = AxLoadA.shape[0]
            MRes = np.zeros(NumAx)
            Ax1Row = 0
            Ax2Row = 0
            for i in range(0, NumAx):
                if AxLoadA[i] <= AxLim2_1:
                    MRes[i] = MRes1[Ax1Row]
                    Ax1Row = Ax1Row + 1
                elif AxLoadA[i] <= AxLim2_2:
                    MRes[i] = MRes2[Ax1Row]
                    Ax1Row = Ax1Row + 1
                else:
                    MRes[i] = 0
    return MRes

# Function ConfineAx(InCells, PMRes, CompFace As Long, Confinement As Long, NSteps As Long, PuMax As Double, Optional Muin)
# Dim i As Long, j As Long, AxLim2_1 As Double, AxLim2_2 As Double

# if Confinement >= 0:
#     if Confinement < 2:
#         'if LoadEcc >= 0: Compface = 1else: Compface = 2
#         if CompFace = 1: InCells(4, 1) = 0else: InCells(7, 1) = 0
#         if IsMissing(Muin):
#             MRes = py_Umom(InCells, Puin, 2, 4)
#        else:
#             MRes = py_Umom(InCells, Puin, 2, 4, Muin)
#         End if

#         For i = 1 To NSteps + 1
#             PMRes(i, 3) = PMRes(i, 2)
#             j = (i - 1) * 2 + 1
#             if j < NSteps + 2:
#                 if PMRes(j, 2) < PMRes(i, 2):
#                     PMRes(i, 3) = PMRes(j, 2)
#                     if PMRes(i, 3) < MRes(i, 1):
#                         PMRes(i, 3) = MRes(i, 1)
#                         Exit For
#                     End if
#                 End if
#            else:
#                 ConfineAx = PMRes
#                 Exit Function
#             End if
#         Next i
#     elif: Confinement = 2:
#         Fc = InCells(9, 1)
#         if Fc > 50:
#             Phi = 0.6
#             Ag = InCells(1, 1) * InCells(2, 1)
#             AxLim2_1 = Phi * 0.3 * Ag * Fc / 1000
#             AxLim2_2 = PuMax * 0.75
#             For i = 1 To NSteps + 1
#                 PMRes(i, 3) = PMRes(i, 2)
#                 if PMRes(i, 1) > AxLim2_1:
#                     PMRes(i, 3) = PMRes(i, 2) * 0.6
#                 elif: PMRes(i, 1) > AxLim2_2:
#                     PMRes(i, 3) = 0
#                 End if
#             Next i
#         End if
#     End if
# End if

# if i < NSteps + 2:
#     For j = i To NSteps + 1
#         PMRes(j, 3) = MRes(j, 1)
#     Next j
# i = j
# End if


# if i < NSteps + 2:
#     For j = i To NSteps + 1
#         PMRes(j, 3) = PMRes(j, 2)
#     Next j
# i = j
# End if
# ConfineAx = PMRes

# End Function

@xl_func
@xl_arg('Sect', 'numpy_column<var>')
@xl_arg('Codeval', 'numpy_column')
@xl_arg('Axial', 'float')
@xl_arg('Out1', 'int')
@xl_arg('Out2', 'int')
@xl_arg('CodeA', 'numpy_row')
@xl_return('numpy_array<var>')
def py_CircU(Sect, Codeval, Axial, Out1, Out2 = 0, CodeA = []):
    
    if type(CodeA) == np.ndarray:
        code = CodeA[0]
        CodeVer = CodeA[1] if len(CodeA) > 1 else 1
        if CodeVer < 1: CodeVer = 1
    else:
        code = 2
        CodeVer = 1
    if code == 1: return py_CircU3600(Sect, Codeval, Axial, Out1, Out2, CodeA)
    
    NRows = Sect.shape[0]
    Loads = np.zeros(2)
    Loads[0] = Axial
    Moment = 0.
    Loads[1] = Moment
    Momin = Moment * 1000000
    Axin = Axial * 1000
    ConcR = Sect[0] / 2
    if Axin != 0: 
        Ecc = Momin / Axin - ConcR 
    else: 
        Ecc = 1000000000.

    CArea = np.pi * ConcR ** 2
    Fc = Sect[4]
    Fs = Sect[5]
    Reod = Sect[1]
    ReoR = Reod / 2
    BarArea = ReoR ** 2 * np.pi
    NumReo = Sect[2]
    ReoCov = Sect[3]
    Es = Sect[6]
    
    Epsu = Codeval[0]
    # if code == 1:
    #     SBType = 3 if CodeVer == 1 else 0
    if Codeval.shape[0] > 6: 
        SBType = int(Codeval[6])
    else: 
        SBType = 0
  
    Alpha2 = Codeval[2]
    Alpha1 = Codeval[5]
    if code == 3:
        if SBType == 0:
            SBFA = np.zeros(8)
            Ec = 0 
            Epscu, Alpha1, R, G, n = Parabfact( code, Fc, SBFA)

            Gamma = Codeval[1]
            if Gamma == 0: Gamma = SBFA[5]
            if Alpha2 == 0: Alpha2 = SBFA[4] / Fc
        else:
            if Alpha2 == 0: Alpha2 = 0.9
            Alpha2 = Alpha2 / 1.5
        
        Fs = Fs / 1.15
        if Alpha1 == 0: Alpha1 = 0.9 / 1.5
        PhiTens = 1
        PhiComp = 1
        
    if SBType > 0:
        if Alpha2 == 0: Alpha2 = 0.9
        SBFA = SBFact(Fc, SBType)
        Epscu = SBFA[0]
        Epsc3 = SBFA[1]
        if Alpha1 == 0:
            Alpha1 = 1 - 0.003 * Fc
            if Alpha1 > 0.85: Alpha1 = 0.85
            if Alpha1 < 0.72: Alpha1 = 0.72
        
        if Alpha2 ==0:
            Alpha2 = SBFA[4] / Fc
        else:
            SBFA[4] = Fc * Alpha2
        
        Ec = Fc * Alpha2 / Epsc3
        if SBType > 1:
            if Codeval.shape[0] > 7: 
                n = Codeval[7]
            else: 
                n = 0
            if n == 0: n = SBFA[2]
        else:
            n = 1
    else:
        Ec = 0 #Sect(8, 1)
        SBFA = np.zeros(8)
        Epscu, Alpha1, R, G, n = Parabfact(code, Fc, SBFA, CodeVer = CodeVer)
        n = 0.
        if Alpha1 == 0: Alpha1 = SBFA[7]
    
    if code != 3:
        # ' Reduce Alpha2 by 5% for AS 3600 rectangular stress block
        if code == 1 and SBType == 0:
            SBFA[4] = SBFA[4] * 0.95
        if Alpha2 == 0: Alpha2 = SBFA[4] / Fc
        RClass = Sect[7]
        Gamma = Codeval[1]
        if Gamma == 0: Gamma = SBFA[5]
    elif SBType >= 1:
        Gamma = Codeval[1]
        if Gamma == 0: Gamma = SBFA[5]
    
    Aconc = np.pi * ConcR ** 2
    Ast = np.pi * Sect[1] ** 2 / 4 * Sect[2]

    # Find reinforcement area properties
    #if ReoStat == 0:
    LAyerA = CircReoLayersU(Sect)
    
    LAyerV = LAyerA[:, 5]
    LAyerV[0] = 0.
    LAyerV[1] = ConcR
    LAyerV[2] = (int(NumReo / 2) + 1)
    NumSects = int(LAyerV[2])
    LAyerV[3] = Fs
    LAyerV[4] = Es
    LAyerV[5] = Ec
    LAyerV[6] = Epscu
    LAyerV[7] = Gamma
    LAyerV[8] = Fc * Alpha2
    LAyerV[9] = np.pi * Sect[1] ** 2 / 4 * Sect[2]
    LAyerV[10] = n

    
    if code == 1:
            PhiTens = 0.85
            PhiComp = 0.6
    elif code == 7:
        PhiTens = 0.9
        if RClass == "S":
            PhiComp = 0.75
        else:
            PhiComp = 0.65
    
    else:
        PhiTens = 0.8
        PhiComp = 0.6
    
    if Codeval[3] != 0: PhiTens = Codeval[3]
    if Codeval[4] != 0: PhiComp = Codeval[4]
    Phi0 = PhiTens
    
    # Check for axial load exceeding capacity in compression
    i = 0
    if code == 3:
        Paxmax = Aconc * Fc * Alpha1 + Ast * (Fs - Fc * Alpha1)
        PhiComp = 1
    else:
        Paxmax = Aconc * Fc * Alpha1 + Ast * (Fs - Fc * Alpha1)

    if Axin > 0:
        if Paxmax * PhiComp < Axin:
            return  np.array(["Axial load exceeds compressive capacity"])


    # Check for axial load exceeding capacity in tension
    Paxmin = -Ast * Fs
    if Axin < 0:
        if Paxmin * PhiTens > Axin:
            return np.array(["Axial load exceeds tensile capacity"])
     
    LAyerV[0] = 0
    YMin = 0
    YMax = Sect[0]
    Func = "CircForceU"
    fun = globals()[Func]
    ku0 = 0. 
    Nub = 0.
    if code != 3:
        # Find Ku0 and Phi0
        YA = sopt.brentq(fun, YMin, YMax, args = LAyerA, xtol = YMax/100000)
        # return np.array([YA])
        DNA0 = YA
        ku0 = DNA0 / LAyerA[NumSects-1, 0]
        if code == 2 or code > 8:
            Phi0 = 1.19 - 13 * ku0 / 12
            if Phi0 < PhiComp: Phi0 = PhiComp
            if RClass == "N":
                if Phi0 > 0.8: Phi0 = 0.8
            else:
                if Phi0 > 0.64: Phi0 = 0.64
            
        elif code == 1:
            Phi0 = 1.24 - 13 * ku0 / 12
            if Phi0 < PhiComp: Phi0 = PhiComp
            if RClass == "N":
                if Phi0 > 0.85: Phi0 = 0.85
            else:
                if Phi0 > 0.65: Phi0 = 0.65


    # Find balance load and Phi factor
        Nub, Nut = NubCirc(LAyerA, code)

        if code == 7:
            Phi = PhiACI(Axin, Nut, Nub, PhiTens, PhiComp)
        else:
            Phi = PhiMom(Axin, Paxmin, Nub, PhiTens, PhiComp, Phi0)
        
        LAyerV[0] = Axin / Phi
    else:
        Phi = 1.
        LAyerV[0] = Axin
    
    # Find decompression force and moment
    XA, LAyerA2 = CircForceU( ConcR * 2, LAyerA, True)
    XA = XA[:, 0]
    PaxDecomp = XA[3] * 1000
    MomDecomp = XA[6] * 1000000
    
    
#      'Find NA depth and forces for Axin
# '    YMax = Sect(1, 1) * Gamma
# '    On Error Resume Next
# '    YA = QuadBrent(Func, YMin, YMax, LAyerA, YMax / 100000)
# '    XA = CircForceU(LAyerA, YA(1, 1), True)
    
    if LAyerA[0, 5] > PaxDecomp:
        CapFac = (LAyerA[0, 5]- PaxDecomp) / (Paxmax - PaxDecomp)
    #    'XA(4, 1) = (PaxDecomp + (Paxmax - PaxDecomp) * CapFac) / 1000
        Pax = (PaxDecomp + (Paxmax - PaxDecomp) * CapFac) / 1000
        XA[2] = XA[2] * Pax / (PaxDecomp / 1000)
        XA[3] = Pax
        XA[1] = Pax - XA[2]
        XA[6] = MomDecomp * (1 - CapFac) / 1000000
        XA[5] = XA[5] * (1 - CapFac)
        XA[4] = XA[6] - XA[5]
    else:
    #'Find NA depth and forces for Axin
        YMax = Sect[0]
        #YA = QuadBrent(Func, YMin, YMax, LAyerA, YMax / 100000)
        YA = sopt.brentq(fun, YMin, YMax, args = LAyerA, xtol = YMax/1000000)
        
        XA, LAyerA2 = CircForceU(YA, LAyerA, True)
        XA = XA[:, 0]
        if Out1 == 11: return np.array(LAyerA2)
        if Out1 == 12: return LAyerA

# '    ReoCent = LAyerA(2, 1)
# '    QComp = XA(7, 1) + XA(8, 1)
# '    Icomp = XA(2, 1) + XA(3, 1)
# '
# '    Aconc = XA(4, 1)
# '    Ast = XA(5, 1)
# '    Acomp = XA(6, 1)
# '    Qconc = XA(7, 1)
# '    QNARnf = XA(8, 1)
# '
# '    Irnf = XA(3, 1)
# '    IConc = XA(2, 1)

    if Out1 < 5: Res2A = np.zeros(3)
    if Out1 == 1:
        Res2A[0] = XA[2] * Phi
        Res2A[1] = XA[1] * Phi
        Res2A[2] = XA[3] * Phi

    elif Out1 == 2:
        Res2A[0] = XA[5] * Phi
        Res2A[1] = XA[4] * Phi
        Res2A[2] = XA[6] * Phi

    elif Out1 == 3:
        Res2A[0] = XA[2]
        Res2A[1] = XA[1]
        Res2A[2] = XA[3]

    elif Out1 == 4:
        Res2A[0] = XA[5]
        Res2A[1] = XA[4]
        Res2A[2] = XA[6]
    
    elif Out1 == 5: # Strain
        Res2A = np.zeros(4)
        Res2A[0] = Epscu #Top face
        Res2A[1] = LAyerA[0, 2] #Top steel
        Res2A[2] = LAyerA[NumSects-1, 2] #Bottom Steel
        Res2A[3] = Res2A[0] * (1 - ConcR * 2 / YA) #Bottom face
        
    elif Out1 == 6: # Stress
        Res2A = np.zeros(3)
        Res2A[0] = LAyerA[8, 5] #Top face
        Res2A[1] = LAyerA[0, 3] #Top steel
        Res2A[2] = LAyerA[NumSects-1, 3] #'Bottom Steel

    elif Out1 == 7:
        Res2A = np.zeros(10)
        Res2A[0] = XA[0]
        Res2A[1] = Phi
        Res2A[2] = Gamma
        Res2A[3] = Alpha2
        Res2A[4] = ku0
        Res2A[5] = Nub / 1000
        Res2A[6] = Phi0
        Res2A[7] = Epscu
        Res2A[8] = 0 #Epsc3
        Res2A[9] = n
        
    elif Out1 == 8:
        Res2A = np.zeros(9)
        Res2A[0] = Nub / 1000
        Res2A[1] = PhiTens
        Res2A[2] = PhiComp
        Res2A[3] = Phi0
        Res2A[4] = Phi
        Res2A[5] = PhiTens * Paxmin / 1000
        Res2A[6] = PhiComp * Paxmax / 1000
        Res2A[7] = PaxDecomp / 1000
        Res2A[8] = MomDecomp / 1000000
        
    elif Out1 == 9:
        Res2A = np.zeros(17, dtype = object)
        Res2A[0] = Sect[0] #D
        Res2A[1] = Sect[1] #Diat
        Res2A[2] = Sect[2] #Numt
        Res2A[3] = Sect[3] #Covt
        Res2A[4] = Sect[4] #Fc
        Res2A[5] = Sect[5] #Fys
        Res2A[6] = Sect[6] #Es
        Res2A[7] = Sect[7] #
        Res2A[8] = code
        Res2A[9] = Codeval[0] #Epsu
        Res2A[10] = Codeval[1] #Gamma
        Res2A[11] = Codeval[2] #Alpha2
        Res2A[12] = Codeval[3] #Phi0
        Res2A[13] = Codeval[4] #PhiComp
        Res2A[14] = Codeval[5] #alpha1
        try: 
            Res2A[15] = Codeval[6] #stresstype
            Res2A[16] = Codeval[7] #stress exponent
        except:
            pass
        
        
    elif Out1 == 10:
        Res2A = np.zeros(14)
        Res2A[0] = XA[0] #DNA
        Res2A[1] = XA[1] #Ps
        Res2A[2] = XA[2] #Pc
        Res2A[3] = XA[3] #P tot
        Res2A[4] = XA[4] #Ms
        Res2A[5] = XA[5] #Mc
        Res2A[6] = XA[6] #M tot
        Res2A[7] = XA[7] #Aconc
        Res2A[8] = XA[8]  #A3
        Res2A[9] = XA[9] #Xcr1
        Res2A[10] = XA[10] #Xcr2
        Res2A[11] = XA[6] / XA[2] * 1000 #XCr3
        Res2A[12] = XA[12] #X2
        Res2A[13] = XA[13] #Pc
        
    if Out1 == 11:
        return LAyerA
    else:
        if Out2 > 0:
            return np.array([Res2A[Out2-1]])
        else:
            return Res2A

@xl_func
@xl_arg('Sect', 'numpy_column<var>')
@xl_arg('Codeval', 'numpy_column')
@xl_arg('Axial', 'float')
@xl_arg('Out1', 'int')
@xl_arg('Out2', 'int')
@xl_arg('CodeA', 'numpy_row')
@xl_return('numpy_array<var>')
def py_CircU3600(Sect, Codeval, Axial, Out1, Out2 = 0, CodeA = []):
    
    NRows = Sect.shape[0]
    Loads = np.zeros(2)
    Loads[0] = Axial
    Moment = 0.
    Loads[1] = Moment
    Momin = Moment * 1000000
    Axin = Axial * 1000
    ConcR = Sect[0] / 2
    if Axin != 0: 
        Ecc = Momin / Axin - ConcR 
    else: 
        Ecc = 1000000000.

    if type(CodeA) == np.ndarray:
        code = CodeA[0]
        CodeVer = CodeA[1] if len(CodeA) > 1 else 1
        if CodeVer < 1: CodeVer = 1
    else:
        code = 1
        CodeVer = 1
    if code != 1: return np.array(["Code must be 1 for AS3600"])

    CArea = np.pi * ConcR ** 2
    Fc = Sect[4]
    Fs = Sect[5]
    Reod = Sect[1]
    ReoR = Reod / 2
    BarArea = ReoR ** 2 * np.pi
    NumReo = Sect[2]
    ReoCov = Sect[3]
    Es = Sect[6]
    
    Epsu = Codeval[0]
    SBType = 2 if CodeVer == 3 else 0
    
    Alpha2 = Codeval[2]
    Alpha1 = Codeval[5]
        
    # if Alpha2 == 0: Alpha2 = 0.9
    SBFA = SBFact3600(Fc, CodeVer, 1)
    if Alpha2 == 0: Alpha2 = SBFA[0]
    Gamma = SBFA[1]
    alphaFc = SBFA[2]
    Epscu = SBFA[3]
    Epsc3 = SBFA[4]
    Ec = SBFA[5]
    kappa = SBFA[6]
    # if Gamma == 1: Gamma = (1- Epsc3 / Epscu)
    if Alpha1 == 0:
        Alpha1 = 1 - 0.003 * Fc
        if Alpha1 > 0.85: Alpha1 = 0.85
        if Alpha1 < 0.72: Alpha1 = 0.72
    
    # if Alpha2 ==0:
    #     Alpha2 = SBFA[4] / Fc
    # else:
    #     SBFA[4] = Fc * Alpha2

    # Ec = Fc * Alpha2 / Epsc3
 
    
    RClass = Sect[7]
    if Codeval[1] >0: Gamma = Codeval[1]
        
    Aconc = np.pi * ConcR ** 2
    Ast = np.pi * Sect[1] ** 2 / 4 * Sect[2]

    # Find reinforcement area properties
    #if ReoStat == 0:
    LAyerA = CircReoLayersU(Sect)
    
    LAyerV = LAyerA[:, 5]
    LAyerV[0] = 0.
    LAyerV[1] = ConcR
    LAyerV[2] = (int(NumReo / 2) + 1)
    NumSects = int(LAyerV[2])
    LAyerV[3] = Fs
    LAyerV[4] = Es
    LAyerV[5] = Ec
    LAyerV[6] = Epscu
    LAyerV[7] = Gamma
    LAyerV[8] = Fc * Alpha2
    LAyerV[9] = np.pi * Sect[1] ** 2 / 4 * Sect[2]
    LAyerV[10] = CodeVer
    LAyerV[11] = kappa
    # if Out1 == 11: return LAyerA
    
    PhiTens = 0.85
    PhiComp = 0.6
    
    if Codeval[3] != 0: PhiTens = Codeval[3]
    if Codeval[4] != 0: PhiComp = Codeval[4]
    Phi0 = PhiTens
    
    # Check for axial load exceeding capacity in compression
    i = 0
    Paxmax = Aconc * Fc * Alpha1 + Ast * (Fs - Fc * Alpha1)

    if Axin > 0:
        if Paxmax * PhiComp < Axin:
            return  np.array(["Axial load exceeds compressive capacity"])


    # Check for axial load exceeding capacity in tension
    Paxmin = -Ast * Fs
    if Axin < 0:
        if Paxmin * PhiTens > Axin:
            return np.array(["Axial load exceeds tensile capacity"])
     
    LAyerV[0] = 0
    YMin = 0
    YMax = Sect[0]
    Func = "CircForceU3600"
    fun = globals()[Func]
    ku0 = 0. 
    Nub = 0.
    # Find Ku0 and Phi0
    YA = sopt.brentq(fun, YMin, YMax, args = LAyerA, xtol = YMax/100000)
    # if Out1 == 11: return LAyerA
    DNA0 = YA
    ku0 = DNA0 / LAyerA[NumSects-1, 0]
    Phi0 = 1.24 - 13 * ku0 / 12
    if Phi0 < PhiComp: Phi0 = PhiComp
    if RClass == "N":
        if Phi0 > 0.85: Phi0 = 0.85
    else:
        if Phi0 > 0.65: Phi0 = 0.65


# Find balance load and Phi factor
    Nub, Nut = NubCirc(LAyerA, code)
    
    Phi = PhiMom(Axin, Paxmin, Nub, PhiTens, PhiComp, Phi0)
    
    LAyerV[0] = Axin / Phi
    LAyerA[:,5] = LAyerV[:]
    # Find decompression force and moment
    XA, LAyerA2 = CircForceU3600( ConcR * 2, LAyerA, True)
    XA = XA[:, 0]
    PaxDecomp = XA[3] * 1000
    MomDecomp = XA[6] * 1000000
    # if Out1 == 11: return LAyerA2
    
#      'Find NA depth and forces for Axin
# '    YMax = Sect(1, 1) * Gamma
# '    On Error Resume Next
# '    YA = QuadBrent(Func, YMin, YMax, LAyerA, YMax / 100000)
# '    XA = CircForceU3600(LAyerA, YA(1, 1), True)
    
    if LAyerA[0, 5] > PaxDecomp:
        CapFac = (LAyerA[0, 5]- PaxDecomp) / (Paxmax - PaxDecomp)
    #    'XA(4, 1) = (PaxDecomp + (Paxmax - PaxDecomp) * CapFac) / 1000
        Pax = (PaxDecomp + (Paxmax - PaxDecomp) * CapFac) / 1000
        XA[2] = XA[2] * Pax / (PaxDecomp / 1000)
        XA[3] = Pax
        XA[1] = Pax - XA[2]
        XA[6] = MomDecomp * (1 - CapFac) / 1000000
        XA[5] = XA[5] * (1 - CapFac)
        XA[4] = XA[6] - XA[5]
    else:
    #'Find NA depth and forces for Axin
        YMax = Sect[0]
        #YA = QuadBrent(Func, YMin, YMax, LAyerA, YMax / 100000)
        YA = sopt.brentq(fun, YMin, YMax, args = LAyerA, xtol = YMax/1000000)
        
        XA, LAyerA2 = CircForceU3600(YA, LAyerA, True)
        XA = XA[:, 0]
        # if CodeVer == 3: LAyerA2[10, 5] = 2
        if Out1 == 11: return LAyerA2
        # if Out1 == 12: return LAyerA

# '    ReoCent = LAyerA(2, 1)
# '    QComp = XA(7, 1) + XA(8, 1)
# '    Icomp = XA(2, 1) + XA(3, 1)
# '
# '    Aconc = XA(4, 1)
# '    Ast = XA(5, 1)
# '    Acomp = XA(6, 1)
# '    Qconc = XA(7, 1)
# '    QNARnf = XA(8, 1)
# '
# '    Irnf = XA(3, 1)
# '    IConc = XA(2, 1)

    if Out1 < 5: Res2A = np.zeros(3)
    if Out1 == 1:
        Res2A[0] = XA[2] * Phi
        Res2A[1] = XA[1] * Phi
        Res2A[2] = XA[3] * Phi

    elif Out1 == 2:
        Res2A[0] = XA[5] * Phi
        Res2A[1] = XA[4] * Phi
        Res2A[2] = XA[6] * Phi

    elif Out1 == 3:
        Res2A[0] = XA[2]
        Res2A[1] = XA[1]
        Res2A[2] = XA[3]

    elif Out1 == 4:
        Res2A[0] = XA[5]
        Res2A[1] = XA[4]
        Res2A[2] = XA[6]
    
    elif Out1 == 5: # Strain
        Res2A = np.zeros(4)
        Res2A[0] = Epscu #Top face
        Res2A[1] = LAyerA[0, 2] #Top steel
        Res2A[2] = LAyerA[NumSects-1, 2] #Bottom Steel
        Res2A[3] = Res2A[0] * (1 - ConcR * 2 / YA) #Bottom face
        
    elif Out1 == 6: # Stress
        Res2A = np.zeros(3)
        Res2A[0] = LAyerA[8, 5] #Top face
        Res2A[1] = LAyerA[0, 3] #Top steel
        Res2A[2] = LAyerA[NumSects-1, 3] #'Bottom Steel

    elif Out1 == 7:
        Res2A = np.zeros(10)
        Res2A[0] = XA[0]
        Res2A[1] = Phi
        Res2A[2] = Gamma
        Res2A[3] = Alpha2
        Res2A[4] = ku0
        Res2A[5] = Nub / 1000
        Res2A[6] = Phi0
        Res2A[7] = Epscu
        Res2A[8] = 0 #Epsc3
        # Res2A[9] = n
        
    elif Out1 == 8:
        Res2A = np.zeros(9)
        Res2A[0] = Nub / 1000
        Res2A[1] = PhiTens
        Res2A[2] = PhiComp
        Res2A[3] = Phi0
        Res2A[4] = Phi
        Res2A[5] = PhiTens * Paxmin / 1000
        Res2A[6] = PhiComp * Paxmax / 1000
        Res2A[7] = PaxDecomp / 1000
        Res2A[8] = MomDecomp / 1000000
        
    elif Out1 == 9:
        Res2A = np.zeros(17, dtype = object)
        Res2A[0] = Sect[0] #D
        Res2A[1] = Sect[1] #Diat
        Res2A[2] = Sect[2] #Numt
        Res2A[3] = Sect[3] #Covt
        Res2A[4] = Sect[4] #Fc
        Res2A[5] = Sect[5] #Fys
        Res2A[6] = Sect[6] #Es
        Res2A[7] = Sect[7] #
        Res2A[8] = code
        Res2A[9] = Codeval[0] #Epsu
        Res2A[10] = Codeval[1] #Gamma
        Res2A[11] = Codeval[2] #Alpha2
        Res2A[12] = Codeval[3] #Phi0
        Res2A[13] = Codeval[4] #PhiComp
        Res2A[14] = Codeval[5] #alpha1
        try: 
            Res2A[15] = Codeval[6] #stresstype
            Res2A[16] = Codeval[7] #stress exponent
        except:
            pass
        
        
    elif Out1 == 10:
        Res2A = np.zeros(14)
        Res2A[0] = XA[0] #DNA
        Res2A[1] = XA[1] #Ps
        Res2A[2] = XA[2] #Pc
        Res2A[3] = XA[3] #P tot
        Res2A[4] = XA[4] #Ms
        Res2A[5] = XA[5] #Mc
        Res2A[6] = XA[6] #M tot
        Res2A[7] = XA[7] #Aconc
        Res2A[8] = XA[8]  #A3
        Res2A[9] = XA[9] #Xcr1
        Res2A[10] = XA[10] #Xcr2
        Res2A[11] = XA[6] / XA[2] * 1000 #XCr3
        Res2A[12] = XA[12] #X2
        Res2A[13] = XA[13] #Pc
        


    if Out1 == 11:
        return LAyerA
    else:
        if Out2 > 0:
            return np.array([Res2A[Out2-1]])
        else:
            return Res2A

@xl_func
@xl_arg('Sect', 'numpy_column<var>')
@xl_arg('ReoLayers', 'numpy_array', ndim=2)
@xl_arg('Codeval', 'numpy_column')
@xl_arg('Axial', 'float')
@xl_arg('Out1', 'int')
@xl_arg('Out2', 'int')
@xl_arg('code', 'int')
@xl_return('numpy_array<var>')
def py_UmomP(Sect, ReoLayers, Codeval, Axial, Out1, Out2 = 0, code = 1):
    # Rectangular section with alternative stress blocks
    if code > 3 and code < 7:
        return np.array(['Invalid code'])
    NRows = Sect.shape[0]
    Loads = np.zeros(2)
    Loads[0] = Axial
    Moment = 0.
    Loads[1] = Moment
    Momin = Moment * 1000000
    Axin = Axial * 1000
    W = Sect[0]
    D = Sect[1]
    if Axin != 0: 
        Ecc = Momin / Axin - (W/2) 
    else: 
        Ecc = 1000000000.

    #CArea = W * D
    Fc = Sect[2]
    Fs = Sect[3]
    Es = Sect[4]

    if Sect.shape[0] > 7:
        KL = Sect[6]
        KR = Sect[7]
    else:
        KL = 0.
        KR = 0.
    
    Epsu = Codeval[0]

    if Codeval.shape[0] > 6: SBType = int(Codeval[6])
  
    Alpha2 = Codeval[2]
    Alpha1 = Codeval[5]
    if code == 3:
        if SBType == 0:
            SBFA = np.zeros(8)
            Ec = 0 
            Epscu, Alpha1, R, G, n = Parabfact( code, Fc, SBFA)

            Gamma = Codeval[1]
            if Gamma == 0: Gamma = SBFA[5]
            if Alpha2 == 0: Alpha2 = SBFA[4] / Fc
        else:
            if Alpha2 == 0: Alpha2 = 1.0 # 0.9
            Alpha2 = Alpha2 / 1.5
        
        Fs = Fs / 1.15
        if Alpha1 == 0: Alpha1 = 1.0 # 0.9
        Alpha1 = Alpha1 / 1.5
        PhiTens = 1
        PhiComp = 1
        
    if SBType > 0:
        if Alpha2 == 0: Alpha2 = 0.9
        SBFA = SBFact(Fc, SBType)
        if Codeval[0] > 0: SBFA[0] = Codeval[0]
        try:
            if Codeval[8] > 0: SBFA[1] = Codeval[8]
        except:
            pass 
        
        if Alpha1 == 0:
            Alpha1 = 1 - 0.003 * Fc
            if Alpha1 > 0.85: Alpha1 = 0.85
            if Alpha1 < 0.72: Alpha1 = 0.72
        
        if Alpha2 ==0:
            Alpha2 = SBFA[4] / Fc
        else:
            SBFA[4] = Fc * Alpha2
        
        if SBType > 1:
            if Codeval.shape[0] > 7: 
                n = Codeval[7]
            else: 
                n = 0
            if n == 0: n = SBFA[2]
        else:
            n = 1
    else:
        Ec = 0 #Sect(8, 1)
        SBFA = np.zeros(8)
        Epscu, Alpha1, R, G, n = Parabfact(code, Fc, SBFA)
        n = 0.
        if Alpha1 == 0: Alpha1 = SBFA[7]

    Epscu = SBFA[0]
    Epsc2 = SBFA[1]
    
    if SBType >= 1: 
        Ec = Fc * Alpha2 / Epsc2
        SBFA[5] = (Epscu - Epsc2)/Epscu
    
    if code != 3:
        if Alpha2 == 0: Alpha2 = SBFA[4] / Fc
        RClass = Sect[5]
        Gamma = Codeval[1]
        if Gamma == 0: Gamma = SBFA[5]
    elif SBType >= 1:
        Gamma = Codeval[1]
        if Gamma == 0: Gamma = SBFA[5]
    
    Aconc = W * D #pi * ConcR ** 2
    # Find reinforcement area properties
    LAyerA, Ast = RectReoLayersU(Sect, ReoLayers)
    
    LAyerV = LAyerA[:, 5]
    LAyerV[0] = 0.
    LAyerV[1] = W
    LAyerV[2] = D
    LAyerV[3] = Fs
    LAyerV[4] = Es
    LAyerV[5] = Ec
    LAyerV[6] = Epscu
    LAyerV[7] = Gamma
    LAyerV[8] = Fc * Alpha2
    LAyerV[9] = n
    NumLayers = ReoLayers.shape[0]
    LAyerV[10] = NumLayers
    LAyerV[11] = Ast
    LAyerV[12] = KL
    LAyerV[13] = KR
    
    
    if code == 1:
            PhiTens = 0.85
            PhiComp = 0.6
    elif code == 7:
        PhiTens = 0.9
        if RClass == "S":
            PhiComp = 0.75
        else:
            PhiComp = 0.65
    
    else:
        PhiTens = 0.8
        PhiComp = 0.6
    
    if Codeval[3] != 0: PhiTens = Codeval[3]
    if Codeval[4] != 0: PhiComp = Codeval[4]
    Phi0 = PhiTens
    
    # Check for axial load exceeding capacity in compression
    i = 0
    if code == 3:
        Paxmax = Aconc * Fc * Alpha1 + Ast * (Fs - Fc * Alpha1)
        PhiComp = 1
    else:
        Paxmax = Aconc * Fc * Alpha1 + Ast * (Fs - Fc * Alpha1)

    if Axin > 0:
        if Paxmax * PhiComp < Axin:
            return  "Axial load exceeds compressive capacity"

    #return LAyerA
    # Check for axial load exceeding capacity in tension
    Paxmin = -Ast * Fs
    if Axin < 0:
        if Paxmin * PhiTens > Axin:
            return "Axial load exceeds tensile capacity"
    
    LAyerV[0] = 0
    YMin = 1e-6
    YMax = Sect[1]
    Func = "RectForceU"
    fun = globals()[Func]
    ku0 = 0. 
#     Phi0 = 0.
    Nub = 0.
    if code != 3:
        # Fnd Ku0 and Phi0
        
        # YA = QuadBrent(Func, YMin, YMax, LAyerV, YMax / 100000)
        #  =py_Brent(Func, a, b, args, FuncType, xtol, rtol, MaxIter, full_out, disp)

    
        YA = sopt.brentq(fun, YMin, YMax, args = LAyerA, xtol = YMax/100000)
        
        DNA0 = YA
        ku0 = DNA0 / LAyerA[NumLayers-1, 0]
        if code == 2 or code > 8:
            Phi0 = 1.19 - 13 * ku0 / 12
            if Phi0 < PhiComp: Phi0 = PhiComp
            if RClass == "N":
                if Phi0 > 0.8: Phi0 = 0.8
            else:
                if Phi0 > 0.64: Phi0 = 0.64
            
        elif code == 1:
            Phi0 = 1.24 - 13 * ku0 / 12
            if Phi0 < PhiComp: Phi0 = PhiComp
            if RClass == "N":
                if Phi0 > 0.85: Phi0 = 0.85
            else:
                if Phi0 > 0.65: Phi0 = 0.65

        
    # Find balance load and Phi factor
        Nub, Nut = NubRect(LAyerA, code)

        if code == 7:
            Phi = PhiACI(Axin, Nut, Nub, PhiTens, PhiComp)
        else:
            Phi = PhiMom(Axin, Paxmin, Nub, PhiTens, PhiComp, Phi0)
        
        LAyerV[0] = Axin / Phi
    else:
        Phi = 1.
        LAyerV[0] = Axin
    
    # Find decompression force and moment
    XA = RectForceU( D, LAyerA, True)
    PaxDecomp = XA[3] * 1000
    MomDecomp = XA[6] * 1000000
    #return XA
    
#      'Find NA depth and forces for Axin
# '    YMax = Sect(1, 1) * Gamma
# '    On Error Resume Next
# '    YA = QuadBrent(Func, YMin, YMax, LAyerA, YMax / 100000)
# '    XA = CircForceU(LAyerA, YA(1, 1), True)
    
    if LAyerA[0, 5] > PaxDecomp:
        CapFac = (LAyerA[0, 5]- PaxDecomp) / (Paxmax - PaxDecomp)
    #    'XA(4, 1) = (PaxDecomp + (Paxmax - PaxDecomp) * CapFac) / 1000
        Pax = (PaxDecomp + (Paxmax - PaxDecomp) * CapFac) / 1000
        XA[2] = XA[2] * Pax / (PaxDecomp / 1000)
        XA[3] = Pax
        XA[1] = Pax - XA[2]
        XA[6] = MomDecomp * (1 - CapFac) / 1000000
        XA[5] = XA[5] * (1 - CapFac)
        XA[4] = XA[6] - XA[5]
    else:
    #'Find NA depth and forces for Axin
        YMax = Sect[1]
        #YA = QuadBrent(Func, YMin, YMax, LAyerA, YMax / 100000)
        YA = sopt.brentq(fun, YMin, YMax, args = LAyerA, xtol = YMax/10000000)
            
        XA = RectForceU(YA, LAyerA, True)
        
# '    ReoCent = LAyerA(2, 1)
# '    QComp = XA(7, 1) + XA(8, 1)
# '    Icomp = XA(2, 1) + XA(3, 1)
# '
# '    Aconc = XA(4, 1)
# '    Ast = XA(5, 1)
# '    Acomp = XA(6, 1)
# '    Qconc = XA(7, 1)
# '    QNARnf = XA(8, 1)
# '
# '    Irnf = XA(3, 1)
# '    IConc = XA(2, 1)

    if Out1 < 5: Res2A = np.zeros(3)
    if Out1 == 1:
        Res2A[0] = XA[2] * Phi
        Res2A[1] = XA[1] * Phi
        Res2A[2] = XA[3] * Phi

    elif Out1 == 2:
        Res2A[0] = XA[5] * Phi
        Res2A[1] = XA[4] * Phi
        Res2A[2] = XA[6] * Phi

    elif Out1 == 3:
        Res2A[0] = XA[2]
        Res2A[1] = XA[1]
        Res2A[2] = XA[3]

    elif Out1 == 4:
        Res2A[0] = XA[5]
        Res2A[1] = XA[4]
        Res2A[2] = XA[6]
    
    elif Out1 == 5: # Strain
        Res2A = np.zeros(4)
        Res2A[0] = Epscu #Top face
        Res2A[1] = LAyerA[0, 2] #Top steel
        Res2A[2] = LAyerA[NumLayers-1, 2] #Bottom Steel
        Res2A[3] = Res2A[0] * (1-D / YA ) #Bottom face
        
    elif Out1 == 6: # Stress
        Res2A = np.zeros(3)
        Res2A[0] = LAyerA[8, 5] #Top face
        Res2A[1] = LAyerA[0, 3] #Top steel
        Res2A[2] = LAyerA[NumLayers-1, 3] #'Bottom Steel

    elif Out1 == 7:
        Res2A = np.zeros(10)
        Res2A[0] = XA[0]
        Res2A[1] = Phi
        Res2A[2] = Gamma
        Res2A[3] = Alpha2
        Res2A[4] = ku0
        Res2A[5] = Nub / 1000
        Res2A[6] = Phi0
        Res2A[7] = Epscu
        Res2A[8] = 0 #Epsc3
        Res2A[9] = n
        
    elif Out1 == 8:
        Res2A = np.zeros(9)
        Res2A[0] = Nub / 1000
        Res2A[1] = PhiTens
        Res2A[2] = PhiComp
        Res2A[3] = Phi0
        Res2A[4] = Phi
        Res2A[5] = PhiTens * Paxmin / 1000
        Res2A[6] = PhiComp * Paxmax / 1000
        Res2A[7] = PaxDecomp / 1000
        Res2A[8] = MomDecomp / 1000000
        
    elif Out1 == 9:
        Res2A = np.zeros(17, dtype = object)
        Res2A[0] = Sect[0] #D
        Res2A[1] = Sect[1] #Diat
        Res2A[2] = Sect[2] #Numt
        Res2A[3] = Sect[3] #Covt
        Res2A[4] = Sect[4] #Fc
        Res2A[5] = Sect[5] #Fys
        #Res2A[6] = Sect[6] #Es
        #Res2A[7] = Sect[7] #
        Res2A[8] = code
        Res2A[9] = Codeval[0] #Epsu
        Res2A[10] = Codeval[1] #Gamma
        Res2A[11] = Codeval[2] #Alpha2
        Res2A[12] = Codeval[3] #Phi0
        Res2A[13] = Codeval[4] #PhiComp
        Res2A[14] = Codeval[5] #alpha1
        try: 
            Res2A[15] = Codeval[6] #stresstype
            Res2A[16] = Codeval[7] #stress exponent
        except:
            pass
        
        
    elif Out1 == 10:
        Res2A = np.zeros(14)
        Res2A[0] = XA[0] #DNA
        Res2A[1] = XA[1] #Ps
        Res2A[2] = XA[2] #Pc
        Res2A[3] = XA[3] #P tot
        Res2A[4] = XA[4] #Ms
        Res2A[5] = XA[5] #Mc
        Res2A[6] = XA[6] #M tot
        Res2A[7] = XA[7] #Aconc
        Res2A[8] = XA[8]  #A3
        Res2A[9] = XA[9] #Xcr1
        Res2A[10] = XA[10] #Xcr2
        Res2A[11] = XA[6] / XA[2] * 1000 #XCr3
        Res2A[12] = XA[12] #X2
        Res2A[13] = XA[13] #Pc
        


    if Out1 == 11:
        return LAyerA
    else:
        if Out2 > 0:
            return Res2A[Out2-1]
        else:
            return Res2A



def CircReoLayersU(Sect):

    ConcR = Sect[0] / 2
    
    CArea = np.pi * ConcR ** 2
#    Ec = Sect(8, 1)
    Reod = Sect[1]
    ReoR = Reod / 2
    BarArea = ReoR ** 2 * np.pi
    NumReo = Sect[2]
    ReoCov = Sect[3]
    Es = Sect[6]
    ReoArc = ConcR - ReoCov - ReoR
# '    MR = Es / Ec
# '    CMR = MR - 1
    
    Nlayers = (int(NumReo / 2) + 1)
    Anginc = np.pi / (Nlayers - 1)
    if Nlayers > 12:
        LAyerA = np.zeros((Nlayers, 6))
    else:
        LAyerA = np.zeros((12, 6))
    
    # 1 Bar depth, 2 ReoXYR Area,
    Ang = 0

    BarsPerRow = 1
    LAyerA[0, 0] = ConcR - ReoArc
    LAyerA[0, 1] = BarArea * BarsPerRow
    LAyerA[0, 3] = 0
    
    BarsPerRow = 2
    for i in range(1, Nlayers-1):
        Ang = Ang + Anginc
        LAyerA[i, 0] = ConcR - ReoArc * np.cos(Ang)
        LAyerA[i, 1] = BarArea * BarsPerRow

    BarsPerRow = 1
    i = i+1
    Ang = Ang + Anginc
    LAyerA[i, 0] = ConcR - ReoArc * cos(Ang)
    LAyerA[i, 1] = BarArea * BarsPerRow
    
    return LAyerA

def RectReoLayersU(Sect, Reolayers):
    Nlayers = Reolayers.shape[0]
    if Nlayers > 14:
        LAyerA = np.zeros((Nlayers, 6))
    else:
        LAyerA = np.zeros((14, 6))
    Es = Reolayers[0, 6]
    # 0 Bar depth, 1 Reo Area,
    LAyerA[0:Nlayers, 0] = Reolayers[:, 0]
    ast = 0.
    for i in range(0, Nlayers):
        BarsPerRow = Reolayers[i, 2]
        Reod = Reolayers[i, 1]
        ReoR = Reod / 2
        BarArea = ReoR ** 2 * np.pi
        LAyerA[i, 1] = BarArea * BarsPerRow
        ast = ast + LAyerA[i, 1]
    return LAyerA, ast
    
@xl_func
@xl_arg('LAyerA', 'numpy_array', ndim=2)
@xl_arg('X')
def CircForceU(X, LAyerA, RtnRes = False):

    Parama2 = np.zeros(6)
    IntA2 = np.zeros(5)
    XTol = 0.0000000001
    OutA = np.zeros((14,1))
    LAyerV = np.copy(LAyerA[:, 5])

# Find force for Neutral axis at X with ULS stress distribution
    Axin = LAyerV[0]  #Loads(1, 1) * 1000
    ConcR = LAyerV[1] #Sect(1, 1) / 2
    #NumReo = Sect(3, 1)
    Nlayers = int(LAyerV[2])  #(int(NumReo / 2) + 1)
    
    Fs = LAyerV[3]  #Sect(6, 1)
    Es = LAyerV[4] #Sect(7, 1)
    Ec = LAyerV[5] #Sect(8, 1)
    
    Epsys = Fs / Es
    Epsu = LAyerV[6] #Sect(9, 1)
    Fc = LAyerV[8]  #Sect(5, 1) * Alpha2
    Gamma = LAyerV[7]  #Sect(9, 1)
#    X = X2 / Gamma
    X2 = X * Gamma
    UseTri = LAyerV[10]
#    if UseTri:
# '        Gamma = (Epsu - Fc / Ec) / Epsu
# '    End if
#     'Alpha2 = Sect(10, 1)
    
    Epsyc = Epsu * (1 - Gamma) #Fc / Ec
    Ast = LAyerV[9] #np.pi * Sect(2, 1) ** 2 / 4 * Sect(3, 1)
    Aconc = np.pi * ConcR ** 2
    if X == 0:
        return Ast * -Fs
            
    Pax = 0
    # Steel force
    ## Check if commented code is needed
    if X2 > ConcR * 2: X2 = ConcR * 2
    Mst = 0.
    LAyerA2 = np.copy(LAyerA)
    
    for j in range(0, Nlayers):
        LAyerA2[j, 2] = Epsu * (1 - LAyerA[j, 0] / X)
        LAyerA2[j, 3] = LAyerA2[j, 2] * Es
        if LAyerA2[j, 2] < 0:
            if LAyerA2[j, 3] < -Fs: LAyerA2[j, 3] = -Fs
        else:
            if LAyerA2[j, 3] > Fs: LAyerA2[j, 3] = Fs
            if UseTri > 0:
                if LAyerA2[j, 2] > Epsyc:
                    LAyerA2[j, 3] = LAyerA2[j, 3] - Fc
                else:
                    LAyerA2[j, 3] = LAyerA2[j, 3] - Fc * (1 - (1 - (LAyerA2[j, 2] / Epsyc)) ** UseTri) # LAyerA2[j, 2] * Ec
            else:
                if LAyerA2[j, 0] <= X2: LAyerA2[j, 3] = LAyerA2[j, 3] - Fc

        LAyerA2[j, 4] = LAyerA2[j, 3] * LAyerA2[j, 1]
        Pax = Pax + LAyerA2[j, 4]
        if RtnRes:
            Mst = Mst + LAyerA2[j, 4] * (ConcR - LAyerA2[j, 0])
    # return LAyerA2
    if RtnRes:
        OutA[1, 0] = Pax / 1000
        OutA[4, 0] = Mst / 1000000
        
    # Concrete Force
    Ix1 = 0. 
    Ix2 = 0.
    Mc = 0.
    if UseTri <= 2:
        if X2 < 0: X2 = 0
        if X2 >= ConcR * 2:
            H = 0
        else:
            H = (ConcR ** 2 - (ConcR - X2) ** 2) ** 0.5
     
        if H > 0:
            Theta = atan2(H, (ConcR - X2))
            Aconc = ConcR ** 2 * (Theta - (sin(2 * Theta) / 2))
            OutA[7, 0] = Aconc
            Xcr1 = (2 * ConcR / 3) * ((sin(Theta) ** 3) / (Theta - sin(Theta) * cos(Theta)))
            Ix1 = Aconc * ConcR ** 2 / 4 * (1 + (2 * (sin(Theta)) ** 3 * cos(Theta)) / ((Theta - sin(Theta) * cos(Theta))))
    
            OutA[9, 0] = Xcr1
            Pax = Pax + Aconc * Fc
            Mc = Aconc * Fc * Xcr1

        Pc = 0.
        if X2 < ConcR * 2:
            if UseTri == 1:
                if X <= ConcR * 2:
                    H = (ConcR ** 2 - (ConcR - X) ** 2) ** 0.5
                else:
                # Xcr1 = 0
                    H = 0
                
                Theta = atan2(H, (ConcR - X))
                A2 = ConcR ** 2 * (Theta - (sin(2 * Theta) / 2))
                Xcr2 = (2 * ConcR / 3) * ((sin(Theta) ** 3) / (Theta - sin(Theta) * cos(Theta)))
                Ix2 = A2 * ConcR ** 2 / 4 * (1 + (2 * (sin(Theta)) ** 3 * cos(Theta)) / ((Theta - sin(Theta) * cos(Theta))))
                A3 = A2 - Aconc
                Ix3 = Ix2 - Ix1
                OutA[8, 0] = A3
                if A3 > 0:
                    Xcr3 = (A2 * Xcr2 - Aconc * Xcr1) / A3
                else:
                    Xcr3 = 0
        
                OutA[10, 0] = Xcr2
                OutA[11, 0] = Xcr3
                Pc = A3 * (X - (ConcR - Xcr3)) / (X - X2) * Fc
                Pax = Pax + Pc
                
                Mc = Mc + Pc * Xcr3 + (Ix3 - A3 * Xcr3 ** 2) * Fc / ((X - X2))
            
            elif UseTri > 1:
                Func = "CircFM"
                fun = globals()[Func]
                Parama2[0] = ConcR
                Parama2[1] = Fc
                Parama2[2] = X - X2
                Parama2[3] = UseTri
                Parama2[4] = X
                Parama2[5] = 1
                IntA2[0] = 0
                IntA2[1] = X - X2
                IntA2[2] = 0.000001
                IntA2[3] = 6
                ResA = quad(fun, IntA2[0], IntA2[1], Parama2)
                Pc = ResA[0]
                Pax = Pax + Pc
                if RtnRes:
                    Parama2[5] = 2
                    ResA = quad(fun, IntA2[0], IntA2[1], Parama2)
                    Mc = Mc + ResA[0]
            
                OutA[11] = Mc / Pc
    #return OutA    

    if RtnRes == False:
        return Pax - Axin    
    else:
        OutA[2] = Pax / 1000 - OutA[1]
        OutA[3] = Pax / 1000
        OutA[5] = (Mc) / 1000000  #  OutA(3, 1) * Xcr3 / 1000
        OutA[6] = OutA[4] + OutA[5]
        OutA[12] = X2
        OutA[13] = Pc / 1000
        OutA[0] = X
        return OutA, LAyerA2
    
@xl_func
@xl_arg('LAyerA', 'numpy_array', ndim=2)
@xl_arg('X')
def RectForceU(X, LAyerA, RtnRes = False):
    LAyerV = LAyerA[:, 5]
# Find force for Neutral axis at X with ULS stress distribution
    Axin = LAyerV[0]  #Loads(1, 1) * 1000
    W = LAyerV[1]
    D = LAyerV[2] #Sect(1, 1) / 2
    n = LAyerV[9]
    Aconc = W * D
    Epsu = LAyerV[6] #Sect(9, 1)
    Fc = LAyerV[8]  #Sect(5, 1) * Alpha2
    Gamma = LAyerV[7]
    X2 = X * Gamma
    #NumReo = Sect(3, 1)
    OutA = np.zeros(14)
    Pax, Mst = Steelforce(X, LAyerA, RtnRes)
    
    OutA[1] = Pax/1000
    OutA[4] = Mst/1000000
    KL = LAyerV[12]
    KR = LAyerV[13]
    KR = 0
    # Concrete Force
    Pc, Mc = ConcForce(Fc, D, X, X2, W, n, RtnRes, OutA, KL, KR)
    Pax = Pax + Pc
    
    #return OutA    

    if RtnRes == False:
        return Pax - Axin    
    else:
        #OutA[2] = Pax / 1000 - OutA[1]
        OutA[3] = Pax / 1000
        OutA[5] = Mc / 1000000  #  OutA(3, 1) * Xcr3 / 1000
        OutA[6] = OutA[4] + OutA[5]
        OutA[12] = X2
        # OutA[13] = Pc / 1000
        OutA[0] = X
        return OutA

def Steelforce(X, LAyerA, RtnRes = False):
    LAyerV = LAyerA[:, 5]
    Nlayers = int(LAyerV[10])  #(int(NumReo / 2) + 1)
    
    Fs = LAyerV[3]  #Sect(6, 1)
    Es = LAyerV[4] #Sect(7, 1)
    Ec = LAyerV[5] #Sect(8, 1)
    
    Epsys = Fs / Es
    Epsu = LAyerV[6] #Sect(9, 1)
    Fc = LAyerV[8]  #Sect(5, 1) * Alpha2
    Gamma = LAyerV[7]  #Sect(9, 1)
#    X = X2 / Gamma
    X2 = X * Gamma
    D = LAyerV[2]
    UseTri = LAyerV[9]
#    if UseTri:
# '        Gamma = (Epsu - Fc / Ec) / Epsu
# '    End if
#     'Alpha2 = Sect(10, 1)
    
    Epsyc = Epsu * (1 - Gamma) #Fc / Ec
    Ast = LAyerV[11] #pi * Sect(2, 1) ** 2 / 4 * Sect(3, 1)
   
    if X == 0:
        return Ast * -Fs, 0.0
            
    Pax = 0
    # Steel force
    
    if X2 > D: X2 = D
    Mst = 0.
    for j in range(0, Nlayers):
        LAyerA[j, 2] = Epsu * (1 - LAyerA[j, 0] / X)
        LAyerA[j, 3] = LAyerA[j, 2] * Es
        if LAyerA[j, 2] < 0:
            if LAyerA[j, 3] < -Fs: LAyerA[j, 3] = -Fs
        else:
            if LAyerA[j, 3] > Fs: LAyerA[j, 3] = Fs
            if UseTri > 0:
                if LAyerA[j, 2] > Epsyc:
                    LAyerA[j, 3] = LAyerA[j, 3] - Fc
                else:
                    LAyerA[j, 3] = LAyerA[j, 3] - LAyerA[j, 2] * Ec
            else:
                if LAyerA[j, 0] <= X2: LAyerA[j, 3] = LAyerA[j, 3] - Fc

        LAyerA[j, 4] = LAyerA[j, 3] * LAyerA[j, 1]
        Pax = Pax + LAyerA[j, 4]
        if RtnRes:
            Mst = Mst + LAyerA[j, 4] * (D/2 - LAyerA[j, 0])

    return Pax, Mst

@xl_func  
@xl_arg('ParamA', 'numpy_array', ndim=1)
def ConcForceF(ParamA, Code = 0, Ver = 0):
    Fc, D, X, X2, W, n, RtnRes = ParamA[0:7]
    OutA = np.zeros(12)
    OutA[1] = ParamA[7]
    return ConcForce(Fc, D, X, X2, W, n, RtnRes, OutA, Code=Code, Ver=Ver)


def ConcForce(Fc, D, X, X2, W, n, RtnRes, OutA, KL = 0, KR = 0, Code = 0, Ver = 0):
    Ix1 = 0. 
    Ix2 = 0.
    Mc = 0.
    H = W
    Pax = OutA[1] * 1000
    # Mst = OutA[4] * 1000000
    if n <= 2:
        if X2 < 0: X2 = 0
     
        if H > 0:
            if KL == 0 and KR == 0:
                Aconc = X2 * H
                Xcr1 = D/2 - X2/2
                Ix1 = H * X2**3 / 3
            else:
                H = D * (KL-KR)
                Aconc = X2 * H/2
                Xcr1 = (D - X2)/3
                Ix1 = H * X2**3 / 3

            OutA[7] = Aconc
            OutA[9] = Xcr1
            Pc = Aconc * Fc
            OutA[2] = Pc / 1000 
            Pax = Pax + Pc
            Mc = Pc * Xcr1

        if X2 < D and n > 0:
            Pc2 = 0.
            if n == 1:       
                A2 = H * X
                Xcr2 = D/2 - (X/2)  
                Ix2 = H * X**3/3
                A3 = A2 - Aconc
                Ix3 = Ix2 - Ix1
                OutA[8] = A3
                if A3 > 0:
                    Xcr3 = (X-X2)/2
                else:
                    Xcr3 = 0
        
                OutA[10] = Xcr2
                OutA[11] = Xcr3
                Pc2 = A3 * (Xcr3) / (X - X2) * Fc
                OutA[13] = Pc2/1000
                Pc = Pc + Pc2
                Pax = Pax + Pc
                
                Mc = Mc + Pc2 * Xcr3 + (Ix3 - A3 * Xcr3 ** 2) * Fc / ((X - X2))
            
            elif n > 1:
                
                Parama2 = np.zeros(11)
                IntA2 = np.zeros(5)
                XTol = 0.0000000001

                Parama2[0] = W
                Parama2[1] = D/2
                Parama2[2] = Fc
                Parama2[3] = X - X2
                Parama2[4] = n
                Parama2[5] = X
                Parama2[6] = 1
                IntA2[0] = 0
                IntA2[1] = X - X2
                IntA2[2] = 0.000001
                IntA2[3] = 6
                if KL == 0 and KR == 0:
                    Func = "RectFM"
                else:
                    Parama2[7] = KL
                    Parama2[8] = KR
                    Func = "TrapFM"
                fun = globals()[Func]
                Parama2[9] = Code
                Parama2[10] = Ver
                ResA = quad(fun, IntA2[0], IntA2[1], Parama2)
                Pc2 = ResA[0]
                Pc = Pc + Pc2
                Pax = Pax + Pc
                if RtnRes:
                    Parama2[6] = 2
                    ResA = quad(fun, IntA2[0], IntA2[1], Parama2)
                    Mc = Mc + ResA[0]
            
                OutA[11] = Mc / Pc
            OutA[2] = Pc / 1000
    return Pc, Mc

    
def NubCirc(Layers, code = 1):
# ' Find Phi for circular section with a loading line starting at zero axial load

    if type(code) == np.ndarray:
        Codeval = code[0]
        Phi0b = code[1]
        Phic = code[2]
    else:
        Codeval = code
        Phi0b = 0.
        Phic = 0.
        
    if Codeval == 3:
        NubA = np.zeros((5,2))
        return NubA

    if Codeval < 3 or Codeval > 7:
        Fys = Layers[3, 5]
        Es = Layers[4, 5]
        Epscu = Layers[6, 5]
        Ku0b = 0.003 / (0.003 + Fys / Es) # Ku0b = Epscu / (Epscu + Fys / Es)

    if Codeval == 1:
        if Phi0b == 0: Phi0b = 0.85
        if Phic == 0: Phic = 0.6
    elif Codeval == 2:
        if Phi0b == 0: Phi0b = 0.8
        if Phic == 0: Phic = 0.6
    elif Codeval == 7:
        if Phi0b == 0: Phi0b = 0.9
        if Phic == 0: Phic = 0.65
        Ku0b = 0.6
        Ku0t = 3 / 8

    NumLayers = int(Layers[2,5])
    D = Layers[NumLayers-1, 0]
    
    # if Code = 7 also find Nut
    if Codeval == 7:
        DNA = D * Ku0t
        Nut = CircForceU(DNA, Layers)
    else:
        Nut = 0.
    
    
    # Find Nu for Ku = Ku0b
    DNA = D * Ku0b
    Layers[0, 5] = 0
    if code == 1:
        return CircForceU3600(DNA, Layers), Nut
    else:
        return CircForceU(DNA, Layers), Nut
    
def NubRect(Layers, code = 1):
# ' Find Phi for rectangular section with a loading line starting at zero axial load

    if type(code) == np.ndarray:
        Codeval = code[0]
        Phi0b = code[1]
        Phic = code[2]
    else:
        Codeval = code
        Phi0b = 0.
        Phic = 0.
        
    if Codeval > 2 and Codeval < 6:
        NubA = np.zeros((5,2))
        return NubA

    if Codeval < 3 or Codeval > 7:
        Fys = Layers[3, 5]
        Es = Layers[4, 5]
        Epscub = 0.003 #Layers[6, 5]
        Ku0b = Epscub / (Epscub + Fys / Es)

    if Codeval == 1:
        if Phi0b == 0: Phi0b = 0.85
        if Phic == 0: Phic = 0.6
    elif Codeval == 2:
        if Phi0b == 0: Phi0b = 0.8
        if Phic == 0: Phic = 0.6
    elif Codeval == 7:
        if Phi0b == 0: Phi0b = 0.9
        if Phic == 0: Phic = 0.65
        Ku0b = 0.6
        Ku0t = 3 / 8

    NumLayers = int(Layers[10,5])
    D = Layers[NumLayers-1, 0]
    
    # if Code = 7 also find Nut
    if Codeval == 7:
        DNA = D * Ku0t
        Nut = RectForceU(DNA, Layers)
    else:
        Nut = 0.
    
    
    # Find Nu for Ku = Ku0b
    DNA = D * Ku0b
    Layers[0, 5] = 0
    return RectForceU(DNA, Layers), Nut

# Function CircSeg(R As Double, D As Double)
# Dim A As Double, Theta As Double, Xcr As Double, ResA(1 To 3, 1 To 1) As Double

#     if D <= R:
#         Theta = WorksheetFunction.Acos((R - D) / R)
#    else:
#         Theta = pi / 2 + WorksheetFunction.Asin((D - R) / R)
#     End if
    
#     A = R ** 2 * (Theta - (sin(2 * Theta) / 2))
#     Xcr = (2 * R / 3) * ((sin(Theta) ** 3) / (Theta - sin(Theta) * cos(Theta)))
#     ResA(1, 1) = A
#     ResA(2, 1) = Xcr
#     ResA(3, 1) = A * Xcr
#     CircSeg = ResA
# End Function

def CircFM(X, Parama):
    R = Parama[0]
    Fc = Parama[1]
    D = Parama[2]
    n = Parama[3]
    DB = Parama[4]
    Out = Parama[5]
    if DB < X: DB = X

    if n == 1:
        res = 2 * Fc * (X) / D * (R ** 2 - (R - DB + X) ** 2) ** 0.5
    else:
        res = 2 * Fc * ((1 - ((D - X) / D) ** n)) * (R ** 2 - (R - DB + X) ** 2) ** 0.5
    if Out == 2: res = res * (R - (DB - X))
    return res


@xl_func
@xl_arg('X')
@xl_arg('Parama', 'numpy_column')
def CircFM3600(X, Parama):
    # Force and moment function for circular sections to AS 3600-2018 and draft 2026
    R, Fc3, DNA, version, epsu, eps0, k, Out = Parama[0:8]
    
    if DNA < X: DNA = X
    chord = 2 * (R ** 2 - (R - DNA + X) ** 2) ** 0.5
    if Out == -1: return chord
    if version < 3:
        res = Fc3 * chord 
    else:
        epsc = epsu * X/DNA
        nu = epsc / eps0
        if nu <= 1:
            res = Fc3 *  ((k*nu-nu**2)/(1+(k-2)*nu)) * chord
        else:
            res = Fc3 * chord
    if Out == 1: 
        return res
    if Out == 2: mom = res * (R - (DNA - X))
    return mom

@xl_func
@xl_arg('LAyerA', 'numpy_array', ndim=2)
@xl_arg('X', 'float')
def CircForceU3600(X, LAyerA, RtnRes = False):
    Parama2 = np.zeros(8)
    IntA2 = np.zeros(5)
    XTol = 0.0000000001
    OutA = np.zeros((14,1))
    LAyerV = np.copy(LAyerA[:, 5])

# Find force for Neutral axis at X with ULS stress distribution
    Axin = LAyerV[0]  #Loads(1, 1) * 1000
    ConcR = LAyerV[1] #Sect(1, 1) / 2
    #NumReo = Sect(3, 1)
    Nlayers = int(LAyerV[2])  #(int(NumReo / 2) + 1)
    
    Fs = LAyerV[3]  #Sect(6, 1)
    Es = LAyerV[4] #Sect(7, 1)
    Ec = LAyerV[5] #Sect(8, 1)
    
    Epsys = Fs / Es
    Epsu = LAyerV[6] #Sect(9, 1)
    Fc = LAyerV[8]  #Sect(5, 1) * Alpha2
    Gamma = LAyerV[7]  #Sect(9, 1)
#    X = X2 / Gamma
    X2 = X * Gamma
    Ver = LAyerV[10]
#    if UseTri:
# '        Gamma = (Epsu - Fc / Ec) / Epsu
# '    End if
#     'Alpha2 = Sect(10, 1)
    
    Epsyc = Epsu * (1 - Gamma) #Fc / Ec
    Esec = Fc/Epsyc
    K = LAyerV[11]  #1.06*Ec/Esec

    Ast = LAyerV[9] #np.pi * Sect(2, 1) ** 2 / 4 * Sect(3, 1)
    Aconc = np.pi * ConcR ** 2
    if X == 0:
        return Ast * -Fs
            
    Pax = 0
    # Steel force
    if X2 > ConcR * 2: X2 = ConcR * 2
    Mst = 0.
    LAyerA2 = np.copy(LAyerA)
    

    for j in range(0, Nlayers):
        LAyerA2[j, 2] = Epsu * (1 - LAyerA[j, 0] / X)
        LAyerA2[j, 3] = LAyerA2[j, 2] * Es
        if LAyerA2[j, 2] < 0:
            if LAyerA2[j, 3] < -Fs: LAyerA2[j, 3] = -Fs
        else:
            if LAyerA2[j, 3] > Fs: LAyerA2[j, 3] = Fs
            if Ver == 3:
                if LAyerA2[j, 2] > Epsyc:
                    LAyerA2[j, 3] = LAyerA2[j, 3] - Fc
                else:
                    LAyerA2[j, 3] = LAyerA2[j, 3] - Fc * (1 - (1 - (LAyerA2[j, 2] / Epsyc)) ** 2) # LAyerA2[j, 2] * Ec
            else:
                if LAyerA2[j, 0] <= X2: LAyerA2[j, 3] = LAyerA2[j, 3] - Fc

        LAyerA2[j, 4] = LAyerA2[j, 3] * LAyerA2[j, 1]
        Pax = Pax + LAyerA2[j, 4]
        if RtnRes:
            Mst = Mst + LAyerA2[j, 4] * (ConcR - LAyerA2[j, 0])
    # return LAyerA2
    if RtnRes:
        OutA[1, 0] = Pax / 1000
        OutA[4, 0] = Mst / 1000000
        
    # Concrete Force
    Ix1 = 0. 
    Ix2 = 0.
    Mc = 0.
    if Ver < 3:
        if X2 < 0: X2 = 0
        if X2 >= ConcR * 2:
            H = 0
        else:
            H = (ConcR ** 2 - (ConcR - X2) ** 2) ** 0.5
     
        if H > 0:
            Theta = atan2(H, (ConcR - X2))
            Aconc = ConcR ** 2 * (Theta - (sin(2 * Theta) / 2))
            OutA[7, 0] = Aconc
            Xcr1 = (2 * ConcR / 3) * ((sin(Theta) ** 3) / (Theta - sin(Theta) * cos(Theta)))
            Ix1 = Aconc * ConcR ** 2 / 4 * (1 + (2 * (sin(Theta)) ** 3 * cos(Theta)) / ((Theta - sin(Theta) * cos(Theta))))
    
            OutA[9, 0] = Xcr1
            Pax = Pax + Aconc * Fc
            Mc = Aconc * Fc * Xcr1

        Pc = 0.
        if X2 < ConcR * 2:
            if Ver < 3:
                if X <= ConcR * 2:
                    H = (ConcR ** 2 - (ConcR - X) ** 2) ** 0.5
                else:
                # Xcr1 = 0
                    H = 0
                
                Theta = atan2(H, (ConcR - X))
                A2 = ConcR ** 2 * (Theta - (sin(2 * Theta) / 2))
                Xcr2 = (2 * ConcR / 3) * ((sin(Theta) ** 3) / (Theta - sin(Theta) * cos(Theta)))
                Ix2 = A2 * ConcR ** 2 / 4 * (1 + (2 * (sin(Theta)) ** 3 * cos(Theta)) / ((Theta - sin(Theta) * cos(Theta))))
                A3 = A2 - Aconc
                Ix3 = Ix2 - Ix1
                OutA[8, 0] = A3
                if A3 > 0:
                    Xcr3 = (A2 * Xcr2 - Aconc * Xcr1) / A3
                else:
                    Xcr3 = 0
        
                OutA[10, 0] = Xcr2
                OutA[11, 0] = Xcr3
                Pc = A3 * (X - (ConcR - Xcr3)) / (X - X2) * Fc
                Pax = Pax + Pc
                
                Mc = Mc + Pc * Xcr3 + (Ix3 - A3 * Xcr3 ** 2) * Fc / ((X - X2))
            
    elif Ver == 3:
        Func = "CircFM3600"
        fun = globals()[Func]
        Parama2[0] = ConcR
        Parama2[1] = Fc
        Parama2[2] = X #-X2
        Parama2[3] = Ver
        Parama2[4] = Epsu
        Parama2[5] = Epsyc
        Parama2[6] = K
        Parama2[7] = 1
        IntA2[0] = 0
        IntA2[1] = X #- X2
        IntA2[2] = 0.000001
        IntA2[3] = 6
        ResA = quad(fun, IntA2[0], IntA2[1], Parama2)
        # if Out == 1: 
        #     return Parama2
        Pc = ResA[0]
        Pax = Pax + Pc
        if RtnRes:
            Parama2[7] = 2
            ResA = quad(fun, IntA2[0], IntA2[1], Parama2)
            Mc = ResA[0] + Mc
    
        OutA[11] = Mc / Pc
    # if RtnRes: return LAyerA2    

    if RtnRes == False:
        return Pax - Axin    
    else:
        OutA[2] = Pax / 1000 - OutA[1]
        OutA[3] = Pax / 1000
        OutA[5] = (Mc) / 1000000  #  OutA(3, 1) * Xcr3 / 1000
        OutA[6] = OutA[4] + OutA[5]
        OutA[12] = X2
        OutA[13] = Pc / 1000
        OutA[0] = X
        return OutA, LAyerA2

    Func = "CircFM3600"
    fun = globals()[Func]
    Res = quad(fun, Limits[1], Limits[2], Parama)
    return Res

def RectFM(X, Parama):
    W = Parama[0]
    DM = Parama[1]
    Fc = Parama[2]
    D = Parama[3]
    n = Parama[4]
    DB = Parama[5]
    Out = Parama[6]
    if Parama.shape[0] > 10:
        Code = Parama[9]
        Ver = Parama[10]
    if DB < X: DB = X
    if Code == 1 and Ver == 3:
        k = n
        res = Fc * (X/D*(k-X/D))/(1+(k-2)*X/D) * W
    else:
        if n == 1:
            res = Fc * X/D * W
        else:
            res = Fc * (1 - ((D - X) / D) ** n) * W
    if Out == 2: res = res * (DM - (DB - X))
    return res

def TrapFM(X, Parama):
    DM = Parama[1]
    Fc = Parama[2]
    D = Parama[3]
    n = Parama[4]
    DB = Parama[5]
    Out = Parama[6]
    KL =  Parama[7]
    KR =  Parama[8]
    W0 = Parama[3]*(KL-KR)
    W = W0 + (KR-KL)*X
    cent = ((KR+KL)*X)/2
    if DB < X: DB = X

    if n == 1:
        res = Fc * X/D * W
    else:
        res = Fc * (1 - ((D - X) / D) ** n) * W
    if Out == 2: 
        res = res * (DM - (DB - X))
    elif Out == 3:
        res = res * cent
    return res

@xl_func
@xl_arg('InCells', 'numpy_column<var>')
@xl_arg('Puin', 'numpy_column')
@xl_arg('Offs1', 'int')
@xl_arg('Offs2', 'int')
@xl_arg('Code', 'int')
@xl_arg('Codeval', 'numpy_column<var>')
@xl_arg('ShearReo', 'numpy_column')
@xl_arg('Vustar', 'float')
@xl_arg('Mustar', 'float')
@xl_return('numpy_column<var>')
def py_UmomPF(InCells, Puin, Offs1, Offs2 = 0, code = 3, Codeval = [], ShearReo =[], VuStar = 0.0, MuStar = 0.0):

    Sign = 1
    if Offs1 < 0:
        Sign == -1
        Offs1 = -Offs1

    if len(Codeval) == 0:  
        Codeval = np.zeros(12)
    else:
        for i in range(0, Codeval.shape[0]):
            if Codeval[i] == None: Codeval[i] = 0.0
    if type(ShearReo) == np.ndarray:  # != []:  
        for i in range(0, ShearReo.shape[0]):
            if np.isnan(ShearReo[i]): ShearReo[i] = 0.0
    
    W = InCells[0]
    D = InCells[1]
    if Sign == 1: 
        Diat = InCells[2] 
        Numt = InCells[3]
        Covt = InCells[4]
        Diab = InCells[5]
        Numb = InCells[6]
        Covb = InCells[7]
    else:
        Diat = InCells[5]
        Numt = InCells[6]
        Covt = InCells[7]
        Diab = InCells[2]
        Numb = InCells[3]
        Covb = InCells[4]
    Fc = InCells[8]
    Fys = InCells[9]
    Es = InCells[10]
    
    SBlock = 1
    if code == 3:
        if Codeval[7] == 0:
            SBlock = 3 
        else: 
            SBlock = Codeval[7]
    
    NumP = Puin.shape[0]
    #if NumP > 1:
    NumOut = NumP
    # if Offs2 == 0: Offs2 = 1
    ResA = np.zeros(NumOut)
    # else:
    #     NumOut = Application.Caller.Rows.Count
    #     ReDim ResA(1 To 12, 1 To 1)
    
    UmomOut = np.zeros(NumOut)

    Pu = Puin[0] * 1000
    dt = Covt + Diat / 2
    DB = D - Covb - Diab / 2
    Ast = Numt * (Diat / 2) ** 2 * np.pi
    Asb = Numb * (Diab / 2) ** 2 * np.pi

    # Set Rmax, concrete reduction factor for unifom load
    if code == 3:
        if Codeval[4] ==0:
            Alphacc = 1.0
        else:
            Alphacc = Codeval[4]
        Rmax = Alphacc / 1.5
    elif code == 4:
        Rmax = 0.67 / 1.5
    elif code == 5:
        Rmax = 0.67 / 1.5
    else:
        return "Invalid Code"

    SBFA = ParabfactPF(code, Fc, SBlock, Codeval)
    #return SBFA
    G = SBFA[5]
    Epscu = SBFA[0]

    if code == 4 or code == 5: Gamma_c = 1.5
    if code == 5: 
        Gamma_s = 1.05 
    else: 
        Gamma_s = 1.15
    
    if code == 4:
        fyst1 = 0.8 * -Fys / Gamma_s
        eyst1 = fyst1 / Es

        fyst2 = -Fys / Gamma_s
        eyst2 = -0.002 + fyst2 / Es

        Es2 = (fyst2 - fyst1) / (eyst2 - eyst1)

        fysc1 = -fyst1
        eysc1 = -eyst1

        fysc2 = Fys / (Gamma_s + Fys / 2000)
        Eys = fysc2 / Es
        eysc2 = 0.002
    else:
        fysc2 = Fys / Gamma_s
        fyst2 = -Fys / Gamma_s
        Eys = fysc2 / Es
    
    fcd = SBFA[4]
    Fcdmax = Fc * Rmax

    # Find Nu0t, ultimate tensile load

    Nu0t = ((Ast + Asb) * fyst2)
    if Pu < Nu0t: 
        return np.array([0])

    #   Find NuD
    Est = Epscu * (1 - dt / D)
    Fst = FindStress(Est, Es, fysc2, code)
# Fst = 434.78
    Esb = Epscu * (1 - DB / D)
    Fsb = FindStress(Esb, Es, fysc2, code)
# Fsb = 70.0
    Ac = W * D * G
    Pc = fcd * Ac
    Pst = Ast * (Fst - fcd)
    if DB < D * G:
        Psb = Asb * (Fsb - fcd)
    else:
        Psb = Asb * (Fsb)

    Nud = Pc + Pst + Psb
    # Moments for Nud
    LAc = D / 2 * (1 - G)
    LAst = -dt + D / 2
    LAsb = -DB + D / 2
    Muc = Pc * LAc
    Must = (Pst * LAst)
    Musb = (Psb * LAsb)
    Mud = Muc + Must + Musb


    #   Find Nu0c, ultimate compressive load

    if code == 3:
        Fsc = SBFA[1] * Es #/ Gamma_s
        if Fsc > fysc2: Fsc = fysc2
        Fsc = Fsc - Fcdmax

    elif code == 4:

        Fsc = ((Fys / (Gamma_s + Fys / 2000) - Fcdmax))
        # Mu0c = ((ast * LAst) + (asb * LAsb)) * (fys / (Gamma_s + fys / 2000))
    else:
        Fsc = ((Fys / (Gamma_s) - Fcdmax))
        # Mu0c = ((ast * LAst) + (asb * LAsb)) * (fys / (Gamma_s) - fcd)

    Pcmax = D * W * Fcdmax
    Pstmax = Ast * Fsc
    Psbmax = Asb * Fsc
    Mstmax = Pstmax * LAst
    Msbmax = Psbmax * LAsb

    Nu0c = Pcmax + Pstmax + Psbmax
    Mu0c = Mstmax + Msbmax

    if type(ShearReo) == np.ndarray and (code == 3 or code==4):
        CalcShear = True
    else:
        CalcShear = False 

    for i in range(0, NumP):
        Pu = Puin[i] * 1000
        if Pu > Nu0c: 
            return 0

        if CalcShear:
            PuStar = Puin[i]
            if code == 3:
                ShearRes = ShearCapEC2(InCells, ShearReo, PuStar, Sign, Offs2, VuStar, MuStar)
            elif code == 4:
                ShearRes = ShearCap5400(InCells, ShearReo, PuStar, Sign, Offs2, VuStar)
            else:
                CalcShear = False
            LongShear = ShearRes[4]
    
        if Pu > Nud:
            IntFact = (Pu - Nud) / (Nu0c - Nud)
            Pc = Pc + (Pcmax - Pc) * IntFact
            Pst = Pst + (Pstmax - Pst) * IntFact
            Psb = Psb + (Psbmax - Psb) * IntFact
            Muc = (Muc - Muc * IntFact) / 1000
            Must = (Must + (Mstmax - Must) * IntFact) / 1000
            Musb = (Musb + (Msbmax - Musb) * IntFact) / 1000
            Mu = (Mud + (Mu0c - Mud) * IntFact) / 1000
            Pcalc = Pu
            Sigst = Pst / Ast
            Sigsb = Psb / Asb
            Est = (Sigst + fcd) / Es
            Esb = (Sigsb + fcd) / Es
            ecb = Epscu + (Esb - Est) * D / (DB - dt)
            DNA = D * Epscu / (Epscu - ecb)
            LAc = (Muc / Pc) * 1000
            Sigcb = fcd * ecb / Epscu
        else:
        
            #   Find position of NA
            if code == 3:
                XP = D
                X, Pc, Pst, Psb, Pcalc, Muc, Must, Musb, Mu, Sigst, Sigsb, Sigcb, Ac = FindNA_EC(Pu, code, SBFA, dt, Eys, DB, W, D, fysc2, fyst2, Ast, Asb, Es, Pc, Pst, Psb)
                Est = Epscu*(1-dt/X)  # (Sigst ) / Es
                Esb = Epscu*(1-DB/X) #(Sigsb) / Es
                ecb = Epscu + (Esb - Est) * D / (DB - dt)
                LAc = (Muc / Pc) * 1000
            else:
               # X, Pc, Pst, Psb, Pcalc, Muc, Must, Musb, Mu, Sigst, Sigsb, Sigcb, Ac
                X, Pc, Pst, Psb, Pcalc, Muc, Must, Musb, Mu, Sigst, Sigsb, Sigcb, Ac = \
                    FindNA_BS(Pu, code, SBFA, dt, Eys, DB, W, D, fysc1, fysc2, fyst1, fyst2, eysc1, eysc2, eyst1, eyst2, Es2, Ast, Asb, Es, Pc, Pst, Psb, Nu0t, Nud, fcd)
                
            # Sigst, Sigsb, 
            # if code == 3: DNA = X
            DNA = X
            #Concrete bottom strain and stress
            ecb = Epscu * (DNA - D) / DNA
            Sigcb = fcd * ecb / Epscu
            if Sigcb < 0: Sigcb = 0

            
        
            # ' Moments
            # '  if code != 3:
            # '  LAc = -(dna * DcFact) / 2 + D / 2
            # '  Muc = (Pc * LAc) / 1000
            # ' End if
            # '    LAst = -dt + D / 2
            # '    LAsb = -db + D / 2
        
            # '    Must = (Pst * LAst) / 1000
            # '    Musb = (Psb * LAsb) / 1000
            # '    Mu = Muc + Must + Musb

#results:

    if Offs1 == 1:
        if Offs2 == 0:
            ResA = np.zeros(4)
            ResA[0] = Pc / 1000
            ResA[1] = Pst / 1000
            ResA[2] = Psb / 1000
            ResA[3] = Pcalc / 1000
            return ResA
        elif Offs2 == 1:
            ResVal = Pc / 1000
        elif Offs2 == 2:
            ResVal = Pst / 1000
        elif Offs2 == 3:
            ResVal = Psb / 1000
        elif Offs2 == 4:
            ResVal = Pcalc / 1000
        else:
            ResVal = "NA"
        return np.array([ResVal])
    elif Offs1 == 2:
        if Offs2 == 0:
            ResA = np.zeros(4)
            ResA[0] = Muc * Sign / 1000
            ResA[1] = Must * Sign / 1000
            ResA[2] = Musb * Sign / 1000
            ResA[3] = Mu * Sign / 1000
            return ResA
        elif Offs2 == 1: 
            ResVal = Muc * Sign / 1000
        elif Offs2 == 2: 
            ResVal = Must * Sign / 1000
        elif Offs2 == 3: 
            ResVal = Musb * Sign / 1000
        elif Offs2 == 4: 
            ResVal = Mu * Sign / 1000
        else:
            ResVal = "NA"
        return np.array([ResVal])
    elif Offs1 == 3: 
        if Offs2 == 0:
            ResA = np.zeros(4)
            if Sign == 1: 
                ResA[0] = Epscu
                ResA[1] = Est
                ResA[2] = Esb
                ResA[3] = ecb
            else: 
                ResA[0] = ecb
                ResA[1] = Esb
                ResA[2] = Est
                ResA[3] = Epscu
            return ResA
        
        elif Offs2 == 1: 
            if Sign == 1: 
                ResVal = Epscu 
            else: 
                ResVal = ecb
        elif Offs2 == 2: 
            if Sign == 1: 
                ResVal = Est 
            else: 
                ResVal = Esb
        elif Offs2 == 3: 
            if Sign == 1: 
                ResVal = Esb 
            else: 
                ResVal = Est
        elif Offs2 == 4: 
            if Sign == 1: 
                ResVal = ecb 
            else: 
                ResVal = Epscu
        else:
            ResVal = "NA"
        return np.array([ResVal])
    elif Offs1 == 4: 
        if Offs2 == 0:
            ResA = np.zeros(4)
            if Sign == 1: 
                ResA[0] = fcd 
                ResA[1] = Sigst 
                ResA[2] = Sigsb 
                ResA[3] = Sigcb 
            else: 
                ResA[0] = Sigcb
                ResA[1] = Sigsb
                ResA[2] = Sigst
                ResA[3] = fcd
            return ResA
 
        elif Offs2 == 1: 
            if Sign == 1: 
                ResVal = fcd 
            else: 
                ResVal = Sigcb
        elif Offs2 == 2: 
            if Sign == 1: 
                ResVal = Sigst 
            else: 
                ResVal = Sigsb
        elif Offs2 == 3: 
            if Sign == 1: 
                ResVal = Sigsb 
            else: 
                ResVal = Sigst
        elif Offs2 == 4: 
            if Sign == 1: 
                ResVal = Sigcb 
            else: 
                ResVal = fcd
        else:
            ResVal = "NA"
        return np.array([ResVal])
    elif Offs1 == 5: 
        if Offs2 == 0:
            ResA = np.zeros(9)
            ResA[0] = DNA
            ResA[1] = -LAc
            ResA[2] = SBFA[0]
            ResA[3] = SBFA[1]
            ResA[4] = SBFA[2]
            ResA[5] = SBFA[3]
            ResA[6] = SBFA[4]
            ResA[7] = SBFA[5]
            ResA[8] = SBFA[6]
            return ResA
        
        elif Offs2 == 1: 
            ResVal = DNA
        elif Offs2 == 2: 
            ResVal = -LAc
        elif Offs2 == 3: 
            ResVal = SBFA[0]
        elif Offs2 == 4: 
            ResVal = SBFA[1]
        elif Offs2 == 5: 
            ResVal = SBFA[2]
        elif Offs2 == 6: 
            ResVal = SBFA[3]
        elif Offs2 == 7: 
            ResVal = SBFA[4]
        elif Offs2 == 8: 
            ResVal = SBFA[5]
        elif Offs2 == 9: 
            ResVal = SBFA[6]
        else:
            ResVal = "NA"
        
    elif Offs1 == 6: 
        if Offs2 == 0:
            ResA = np.zeros(12)
            ResA[0] = W
            ResA[1] = D
            if Sign == 1: 
                ResA[2] = Diab 
                ResA[3] = Numb 
                ResA[4] = Covb 
                ResA[5] = Diat
                ResA[6] = Numt 
                ResA[7] = Covt
            else: 
                ResA[2] = Diat
                ResA[3] = Numt
                ResA[4] = Covt
                ResA[5] = Diab
                ResA[6] = Numb
                ResA[7] = Covb
            ResA[8] = Fc
            ResA[9] = Fys
            ResA[10] = Es
            ResA[11] = Pu / 1000
            return ResA
            
        elif Offs2 == 1: 
            ResVal = W
        elif Offs2 == 2: 
            ResVal = D
        elif Offs2 == 3: 
            if Sign == 1: 
                ResVal = Diab 
            else: 
                ResVal = Diat
        elif Offs2 == 4: 
            if Sign == 1: 
                ResVal = Numb 
            else: 
                ResVal = Numt
        elif Offs2 == 5: 
            if Sign == 1: 
                ResVal = Covb 
            else: 
                ResVal = Covt
        elif Offs2 == 6: 
            if Sign == 1: 
                ResVal = Diat 
            else: 
                ResVal = Diab
        elif Offs2 == 7: 
            if Sign == 1: 
                ResVal = Numt 
            else: 
                ResVal = Numb
        elif Offs2 == 8: 
            if Sign == 1: 
                ResVal = Covt 
            else: 
                ResVal = Covb
        elif Offs2 == 9: 
            ResVal = Fc
        elif Offs2 == 10: 
            ResVal = Fys
        elif Offs2 == 11: 
            ResVal = Es
        elif Offs2 == 12: 
            ResVal = Pu / 1000
        else: 
            ResVal = "NA"
        
    elif Offs1 == 7:
        if Offs2 == 0:
            ResA = np.zeros(10)
            ResA[0] = DNA * G
            ResA[1] = Ac
            if Sign == 1: 
                ResA[2] = Ast
                ResA[3] = Asb
                ResA[5] = dt
                ResA[6] = DB    
            else: 
                ResA[2] = Asb
                ResA[3] = Ast
                ResA[5] = DB
                ResA[6] = dt
            ResA[4] = Eys #eyst2
            ResA[7] = Nu0t / 1000
            ResA[8] = Nu0c / 1000
            ResA[9] = Nud / 1000
            return ResA
            
        elif Offs2 == 1: 
            ResVal = DNA * G
        elif Offs2 == 2: 
            ResVal = Ac
        elif Offs2 == 3: 
            if Sign == 1: 
                ResVal = Ast 
            else: 
                ResVal = Asb
        elif Offs2 == 4: 
            if Sign == 1: 
                ResVal = Asb 
            else: 
                ResVal = Ast
        elif Offs2 == 5: 
            ResVal = eyst2
        elif Offs2 == 6: 
            if Sign == 1: 
                ResVal = dt 
            else: 
                ResVal = DB
        elif Offs2 == 7: 
            if Sign == 1: 
                ResVal = DB 
            else: 
                ResVal = dt
        elif Offs2 == 8: 
            ResVal = Nu0t / 1000
        elif Offs2 == 9: 
            ResVal = Nu0c / 1000
        elif Offs2 == 10: 
            ResVal = Nud / 1000
        else: 
            ResVal = "NA"
        
        if Offs2 > 0:
            if NumP == 1:
                return ResVal
            else:
                ResA[i] = ResVal

    elif Offs1 == 8:
        if Offs2 == 0:
            ResA = ShearRes
        else:
            ResA = ShearRes[Offs2-1]

    elif Offs1 == 9:
        ResA = SBFA 

    return ResA

    
def FindNA_EC(Pu, code, SBFA, dt, Eys, DB, W, D, fysc2, fyst2, Ast, Asb, Es, Pc, Pst, Psb):
    # Dim A_ As Double, B_ As Double, c_ As Double
    # Dim asl As Double, Dst As Double
    # Dim Dccomp As Double, GB As Double, GTFAct As Double, GBFact As Double, SumFact As Double
    # Dim dna1 As Double, DNA2 As Double, CNAA(1 To 4, 1 To 2) As Double, CNAA2(1 To 6, 1 To 3)
    # Dim i As Long, j As Long, K As Long, m As Long, n As Long, NAZoneT As Long, NAZoneB As Long

    # Find critical NA levels
    FcR = SBFA[4]
    Epscu = SBFA[0]
    G = SBFA[5]
    DcFact = SBFA[6]
    CNAA = np.zeros((4, 2))
    CNAA2 = np.zeros((6, 3))
    CNAA[0, 0] = dt * Epscu / (Epscu + Eys)  # yield top steel in tension
    CNAA[1, 0] = dt / G                      # top steel inside compression block
    if Epscu > Eys :  
        CNAA[2, 0] = dt * Epscu / (Epscu - Eys) 
    else: 
        CNAA[2, 0] = 10000000000  # top steel yield in compression
    CNAA[3, 0] = 10000000000
    
    CNAA[0, 1] = DB * Epscu / (Epscu + Eys)  # yield bottom steel in tension
    CNAA[1, 1] = DB / G                      # bottom steel inside compression block
    if Epscu > Eys :  
        CNAA[2, 1] = DB * Epscu / (Epscu - Eys) 
    else: 
        CNAA[2, 1] = 10000000000   # bottom steel yield in compression
    CNAA[3, 1] = 10000000000
    j = 0
    K = 0
    
    for i in range(0, 6):
        if CNAA[j, 0] < CNAA[K, 1] : 
            CNAA2[i, 0] = CNAA[j, 0]
            if j < 3 :  j = j + 1
        else:
            CNAA2[i, 0] = CNAA[K, 1]
            if K < 3 :  K = K + 1
        CNAA2[i, 1] = j - 1
        CNAA2[i, 2] = K - 1
    
    A_ = FcR * G * W
    NAZoneT = 0.
    NAZoneB = 0.
    n = 0
    for i in range(0, 7):
        if i > 0 : 
            NAZoneT = CNAA2[i-1, 1]+1
            NAZoneB = CNAA2[i-1, 2]+1
        B_ = 0
        c_ = 0
        if NAZoneT == 0:
            B_ = -(fysc2 * Ast)
        elif NAZoneT == 1:
            B_ = Epscu * Es * Ast
            c_ = -(Epscu * dt) * Es * Ast
        elif NAZoneT == 2:
            B_ = (Epscu * Es - FcR) * Ast
            c_ = -(Epscu * dt) * Es * Ast
        elif NAZoneT == 3:
            B_ = (fysc2 - FcR) * Ast
        
        if NAZoneB == 0:
            B_ = B_ - (fysc2 * Asb)
        elif NAZoneB == 1:
            B_ = B_ + Epscu * Es * Asb
            c_ = c_ - (Epscu * DB) * Es * Asb
        elif NAZoneB == 2:
            B_ = B_ + (Epscu * Es - FcR) * Asb
            c_ = c_ - (Epscu * DB) * Es * Asb
        elif NAZoneB == 3:
            B_ = B_ + (fysc2 - FcR) * Asb
        B_ = B_ - Pu
        
        # if Xp <= D / G : 
        #     a_ = R * fc * G * W
        # Else
        #     b_ = b_ + W * D * R * fc
        # End If
        
        dna1 = 0.0
        DNA2 = 0.0
        if A_ == 0 : 
            X = -c_ / B_
        else:
            if B_ ** 2 - 4 * A_ * c_ > 0 : 
                dna1 = (-B_ + (B_ ** 2 - 4 * A_ * c_) ** 0.5) / (2 * A_)
                DNA2 = (-B_ - (B_ ** 2 - 4 * A_ * c_) ** 0.5) / (2 * A_)
            
            if dna1 > 0 :  
                X = dna1 
            else: 
                X = DNA2


        if X <= CNAA2[i, 0]: 
            Dccomp = X * G
            Pdiff, Pc, Pst, Psb, Pcalc, Sigst, Sigsb, Ac = CheckPu(Pu, FcR, code, Epscu, dt, DB, X, G, D, W, Es, fysc2, fyst2, Ast, Asb)
            break
        
        # Xp = (Xp + X) / 2
        n = n + 1
        #  if PDiff < 1 :  Exit For
        # if X > Xp :  Exit For
    #Next i


    ecb = Epscu * (X - D) / X
    Sigcb = FcR * ecb / Epscu

    # if Code = 9 : 
    # GB = 1 - Gt
    # GTFAct = Gt * (1 - Gt / 2)
    # GBFact = GB ** 2 * 0.6
    # SumFact = (GTFAct + GBFact * 2 / 3) / G
    # LAc = (D / 2 - X + X * SumFact)
    # Else
    LAc = D / 2 - X * (1 - DcFact)
   #  End If

    LAst = -dt + D / 2
    LAsb = -DB + D / 2
    Muc = (Pc * LAc) / 1000
    Must = (Pst * LAst) / 1000
    Musb = (Psb * LAsb) / 1000
    Mu = Muc + Must + Musb
    return X, Pc, Pst, Psb, Pcalc, Muc, Must, Musb, Mu, Sigst, Sigsb, Sigcb, Ac


def CheckPu(Pu, FcR, code, Epscu, dt, DB, X, G, D, W, Es, fysc2, fyst2, Ast, Asb):
#Dim Ds As Double
    Est = 0.0
    Esb = 0.0
    if abs(X) > 0:
        Est = Epscu * (1 - dt / X)
        Esb = Epscu * (1 - DB / X)

    if code < 9 : 
        Ds = X * G
        if Ds > D :  Ds = D
    else:
        if X > D :  X = D
        Ds = X * G
    
    Ac = Ds * W
    # if Code = 9 : 
    # Ac = Ac + (X - Ds) * 2 / 3 * W

    SigC = FcR
    Pc = Ac * SigC
    # if Code = 9 :  ds = X

    Sigst = Est * Es
    if Sigst > fysc2 :  Sigst = fysc2
    if Sigst < fyst2 :  Sigst = fyst2
    Sigsb = Esb * Es
    if Sigsb > fysc2 :  Sigsb = fysc2
    if Sigsb < fyst2 :  Sigsb = fyst2

    Pst = Sigst * Ast

    if Ds > dt :  Pst = Pst - Ast * SigC
    Psb = Sigsb * Asb
    if Ds > DB :  Psb = Psb - Asb * SigC

    Pcalc = (Pc + Pst + Psb)

    Pdiff = abs(Pcalc - Pu)
    return Pdiff, Pc, Pst, Psb, Pcalc, Sigst, Sigsb, Ac


            
def FindNA_BS(Pu, code, SBFA, dt, Eys, DB, W, D, fysc1, fysc2, fyst1, fyst2, eysc1, eysc2, eyst1, eyst2, Es2, Ast, Asb, Es, Pc, Pst, Psb, Nu0t, Nud, fcd): 
#     Dim Pdiff As Double, DNAMin As Double, DNAMax As Double, Slope As Double
#     Dim Pmin As Double, Pmax As Double, n As Long
    Ptol = 1.0
    FcR = SBFA[4]
    Epscu = SBFA[0]
    G = SBFA[5]
    DcFact = SBFA[6]
    
    DNAMin = 0.01
    Pmin = Nu0t
    DNAMax = D
    Pmax = Nud
    Slope = (Pmax - Pmin) / D
    DNA = (Pu - Pmin) / Slope
    Pdiff = Pu - Pmin
    n = 0
    while abs(Pdiff) > Ptol and n <= 20:
        Est = Epscu * (1 - dt / DNA)
        Fst = FindStress(Est, Es, fysc2, code, fysc1, fyst1, fyst2, eysc1, eysc2, eyst1, eyst2, Es2)
        if dt < DNA * G: Fst = Fst - fcd
        # Esteel, Es, fysc2, code, fysc1 = 0, fyst1 = 0, fyst2 = 0, eysc1 = 0, eysc2 = 0, eyst1 = 0, eyst2 = 0, Es2 = 0
        Esb = Epscu * (1 - DB / DNA)
        Fsb = FindStress(Esb,  Es, fysc2, code, fysc1, fyst1, fyst2, eysc1, eysc2, eyst1, eyst2, Es2)
        if DB < DNA * G: Fsb = Fsb - fcd
        
        Ac = W * DNA * G
        Pc = fcd * Ac
        Pst = Ast * Fst
        Psb = Asb * Fsb
        Pcalc = Pc + Pst + Psb
        Pdiff = Pcalc - Pu

        if Pdiff > 0:
            DNAMax = DNA
            Pmax = Pcalc
            Slope = (Pcalc - Pmin) / (DNA - DNAMin)
        else:
            DNAMin = DNA
            Pmin = Pcalc
            Slope = (Pmax - Pcalc) / (DNAMax - DNA)

        DNA = DNA - Pdiff / Slope
        if DNA < DNAMin: DNA = DNAMin
        if DNA > DNAMax: DNA = DNAMax
        n = n + 1
#     Loop
    
    X = DNA
    ecb = Epscu * (X - D) / X
    Sigcb = SigC * ecb / Epscu

    LAc = D / 2 - X * (1 - DcFact)

    LAst = -dt + D / 2
    LAsb = -DB + D / 2
    Muc = (Pc * LAc) / 1000
    Must = (Pst * LAst) / 1000
    Musb = (Psb * LAsb) / 1000
    Mu = Muc + Must + Musb
    return X, Pc, Pst, Psb, Pcalc, Muc, Must, Musb, Mu, Fst, Fsb, Sigcb, Ac

# Public Sub CheckPuBS(A, b, c, DNA)
# Dim Ds As Double ', G, Ac, W, ast, asb, fc, R, fys, epscu, Est, Esb, Es, Pc, Pst, Psb, Pu, Pdiff, dt, db, D, Pcalc, SigC, Sigst, Sigsb
    
#     Dim dna1 As Double, DNA2 As Double
    
    
#     if b ** 2 - 4 * A * c > 0: dna1 = (-b + (b ** 2 - 4 * A * c) ** 0.5) / (2 * A)
#     if b ** 2 - 4 * A * c > 0: DNA2 = (-b - (b ** 2 - 4 * A * c) ** 0.5) / (2 * A)
#     if dna1 > 0: DNA = dna1 else: DNA = DNA2
    
#     Est = Epscu * (1 - dt / DNA)
#     Esb = Epscu * (1 - DB / DNA)
    
#     Ds = DNA * G
#     if Ds > D: Ds = D
#     Ac = Ds * W
    
#     if DNA > dt: Ac = Ac - Ast
#     if DNA > DB: Ac = Ac - Asb
    
#     SigC = -Fc * R
#     Sigst = Est * Es
#     if Sigst > Fys: Sigst = Fys
#     if Sigst < -Fys: Sigst = -Fys
#     Sigsb = Esb * Es
#     if Sigsb > Fys: Sigsb = Fys
#     if Sigsb < -Fys: Sigsb = -Fys
    
    
#     Pc = Ac * SigC / 1000
#     Pst = Sigst * Ast / 1000
#     Psb = Sigsb * Asb / 1000
    
#     Pcalc = -(Pc + Pst + Psb)
    
#     Pdiff = abs(Pcalc * 1000 - Pu)
# End Sub


def FindStress(Esteel, Es, fysc2, code, fysc1 = 0, fyst1 = 0, fyst2 = 0, eysc1 = 0, eysc2 = 0, eyst1 = 0, eyst2 = 0, Es2 = 0):
    if code != 4:
        Fsteel = Esteel * Es
        if abs(Fsteel) > fysc2: Fsteel = fysc2 * Fsteel/abs(Fsteel)
    else:
        if Esteel > eysc2: Fsteel = fysc2
        if Esteel <= eysc2 and Esteel > eysc1: Fsteel = fysc1 + (Esteel - eysc1) * Es2
        if Esteel <= eysc1 and Esteel > eyst1: Fsteel = Esteel * Es
        if Esteel <= eyst1 and Esteel > eyst2: Fsteel = fyst1 + (Esteel - eyst1) * Es2
        if Esteel <= eyst2: Fsteel = fyst2
    return Fsteel



def ParabfactPF(Code, Fc, SBlock = 2, Codeval = []):
# Dim n As Double, GammaT As Double, GammaB As Double, max2, SBlock As Long
# Dim LATop As Double, LABot As Double, G2 As Double, Rfm As Double, Ec0 As Double
# Dim PFact As Double, PRect As Double, MRect As Double, PParab As Double, MParab As Double, MaxStress As Double, XFact As Double, Epscm
    if len(Codeval) == 0:
        Codeval = np.zeros(12)
    else:
        if Code == 3: SBlock = Codeval[7]
    if SBlock == 0: SBlock = 3
    
    SBFA = np.zeros(8)
    R = 0.
    G = 0.
    Epscu = 0.
    Alpha1 = 0.
    Epscm = 0.
    n = 0.
    GammaT = 0.
    if Code == 1 or Code == 2 or Code == 8 or Code == 14:
        # ' Alpha1 = concrete stress reduction factor for squash load
        # ' R = concrete stress reduction factor for NA within section
        # ' G = stress block depth factor
        Epscu = 0.003
        Alpha1 = 0.85
        if Fc > 50: Alpha1 = 1 - 0.003 * Fc
        if Alpha1 < 0.72: Alpha1 = 0.72

        if Code == 1:
            R = 0.85 - 0.0015 * Fc
            if R < 0.67: R = 0.67
            G = 0.97 - 0.0025 * Fc
            if G < 0.67: G = 0.67
        
        elif Code == 2:
            R = 1 - 0.003 * Fc
            if R > 0.85: R = 0.85
            if R < 0.67: R = 0.67
            G = 1.05 - 0.007 * Fc
            if G > 0.85: G = 0.85
            if G < 0.67: G = 0.67

        elif Code == 8 or Code == 14:
            R = 0.85
            if Fc < 28: 
                max2 = 0 
            else: 
                max2 = 0.007 * (Fc - 28)
            if max2 > 0.2: 
                G = 0.65 
            else:
                G = 0.85 - max2
        
        DcFact = 1 - G / 2
    elif Code == 4:
        Epscm = 0.000244 * (Fc / 1.5) ** 0.5
        Epscu = 0.0035
        R = 0.67 / 1.5
        MaxStress = Fc * R
        Alpha2 = 0.67
        Ec0 = (5500 * (Fc / 1.5) ** 0.5)
        PFact = 11287313.43
        PRect = (Epscu - Epscm) / Epscu
        MRect = PRect * (1 - PRect / 2)
        PParab = ((Ec0 * Epscm ** 2 / 2 - PFact * Epscm ** 3 / 3)) / (MaxStress * Epscu)
        MParab = ((Ec0 * Epscm ** 3 / 3 - PFact * Epscm ** 4 / 4)) / (MaxStress * Epscu ** 2)


        XFact = 2 * (1 - ((MRect + MParab) / (PRect + PParab)))
        G = XFact
        R = 0.67 / 1.5 * (PRect + PParab) / (XFact)
        DcFact = 1 - G / 2

    elif Code == 5:
        Epscm = 0.00024 * (Fc / 1.5) ** 0.5
        Epscu = 0.0035
        R = 0.67 / 1.5
        MaxStress = Fc * R
        Alpha2 = 0.67
        Ec0 = (5500 * (Fc / 1.5) ** 0.5)
        PFact = 11284722
        PRect = (Epscu - Epscm) / Epscu
        MRect = PRect * (1 - PRect / 2)
        PParab = ((Ec0 * Epscm ** 2 / 2 - PFact * Epscm ** 3 / 3)) / (MaxStress * Epscu)
        MParab = ((Ec0 * Epscm ** 3 / 3 - PFact * Epscm ** 4 / 4)) / (MaxStress * Epscu ** 2)


        XFact = 2 * (1 - ((MRect + MParab) / (PRect + PParab)))
        G = XFact
        R = 0.67 / 1.5 * (PRect + PParab) / (XFact)
        DcFact = 1 - G / 2


    elif Code == 7:
        Alpha1 = 0.85
        Epscu = 0.003
        G = 0.85
        R = 0.85
        if Fc > 28:
            G = G - 0.05 * (Fc - 28) / 7
            if G < 0.65: G = 0.65
        DcFact = 1 - G / 2

    elif Code == 9 or Code == 10 or Code ==3:
# ' Stress reduction factor for rectangular stress block
        if Code == 3:
            Annex = Codeval[0]
            if Codeval[4] > 0:
                Alpha1 = Codeval[4]
            elif Annex == 1:
                Alpha1 = 0.85
            else:
                Alpha1 = 1.0
        else:
            Alpha1 = 0.85
            if Fc > 50: Alpha1 = 1 - 0.003 * Fc
            if Alpha1 < 0.72: Alpha1 = 0.72
        R = 1.0 # 0.9
#  Strain limits and n for parabolic stress block
        Epscu = Codeval[9]
        Epscm = Codeval[10]
        n = Codeval[8]
        if SBlock == 2: n = 1
        if Fc <= 50:
            if Epscu == 0: Epscu = 0.0035
            if Epscm == 0: Epscm = 0.002
            n = 2
        else:
            if Fc < 90:
                if Epscu == 0: Epscu = 0.0026 + 0.035 * ((90 - Fc) / 100) ** 4
                if n == 0: n = 1.4 + 23.4 * ((90 - Fc) / 100) ** 4
            else:
                if Epscu == 0: Epscu = 0.0026
                if n == 0: n = 1.4
            if Epscm == 0: 
                Epscm = 0.002 + 0.000085 * (Fc - 50) ** 0.53
                if Epscm > 0.0026: Epscm = 0.0026
# ' Depth factor to convert parabolic block to rectangular
        if SBlock > 1:
            GammaT = (Epscu - Epscm) / Epscu
            GammaB = 1 - GammaT
            G = GammaT + GammaB * (n / (n + 1))

            LATop = 1 - GammaT / 2
            LABot = GammaB * (1 - ((n + 1) / (2 * (n + 2))))

            DcFact = (GammaT * LATop + (G - GammaT) * LABot) / G

            if Code == 10 or (Code == 3 and SBlock > 1):
                G2 = (1 - DcFact) * 2    # G * DcFact / 0.5
                R = Alpha1 * G / G2
                G = G2
        else:
            G = Codeval[11]
            if G == 0:
                if Fc <= 50 :
                    G = 0.8
                elif Fc < 90:
                    G = 0.8 - (Fc - 50) / 400
                else:
                    G = 0.7
       
            GammaT = G
            DcFact = 1 - G / 2
  #  Concrete reduction factor for EC2      
    if Code == 3:
        if SBlock > 1:
            R = R / 1.5
        elif SBlock == 1:
            R = Alpha1/ 1.5
            n = 0
            if Fc <= 50:
                # Epscu = 0.0035
                G = 0.8
            else:
                if Fc < 90:
                    # Epscu = 0.0026 + 0.035 * ((90 - Fc) / 100) ** 4
                    # G = 0.8 - (Fc - 50) / 400
                    R = R * (1 - (Fc - 50) / 200)
                else:
                    # Epscu = 0.0026
                    # G = 0.7
                    R = R * 0.8
            DcFact = 1 - G / 2
# ' Additional reduction factor
        if Codeval[3] != 0: R = R / Codeval[3]

    SBFA[0] = Epscu
    SBFA[1] = Epscm
    SBFA[2] = n
    SBFA[3] = GammaT
    SBFA[4] = Fc * R
    SBFA[5] = G
    SBFA[6] = DcFact
    SBFA[7] = R
    return SBFA

def ShearCap5400(UMomin, ShearReo, PuStar, Sign, Offs2, VuStar, MuStar = [], PreStressA = []):
    
    # ' Load factors for prestress Cl 4.2.3
    Gammafpmax = 1.15
    Gammafpmin = 0.87
    ResA = np.zeros(10)
    # ' Factors for shear Cl 5.3.3.2
    if ShearReo.shape[0] > 5 :
        Gammamss = ShearReo[5]
        if ShearReo.shape[0] > 7: Fcumax = ShearReo[7]

    if Gammamss == 0: Gammamss = 1.25
    if Fcumax == 0: Fcumax = 40
    
    W = UMomin[0]
    Fc = UMomin[8]
    if Fc > Fcumax: Fc = Fcumax
    RtFc = Fc ** 0.5
    Fst = UMomin[9]

    Diast = ShearReo[0]
    Dias = ShearReo[1]
    Nums = ShearReo[2]
    S = ShearReo[3]
    fysv = ShearReo[4]
    
    D = UMomin[1]
    Ac = W * D
    Covt = UMomin[4]
    Covb = UMomin[7]
    Es = UMomin[10]
    if UMomin.shape[0] > 13 : Ec = UMomin[13]
        
    if ShearReo.shape[0] > 6: 
        Covs = ShearReo[6] 
    else: 
        Covs = Covb
    if Sign >= 0:
        d0 = D - UMomin[5] / 2 - UMomin[7]
        Ast = np.pi * (UMomin[5] / 2) ** 2 * UMomin[6]
    else:
        d0 = D - UMomin[2] / 2 - UMomin[4]
        Ast = np.pi * (UMomin[2] / 2) ** 2 * UMomin[3]
    
    Acp = W * d0
    Uc = (W + D) * 2
    Asvmin = 0.4 * W * S / (0.8 * fysv) #' 5.3.3.2
    
        
    Asv = (2 * (Diast / 2) ** 2 + Nums * (Dias / 2) ** 2) * np.pi
    ResA[8] = Asvmin
    ResA[9] = Asv
    
    # If IsMissing(PreStressA) = False Then
    #     If TypeName(PreStressA) = "Range" Then PreStressA = PreStressA.Value2
    #     NumRows = UBound(PreStressA)
    #     Pst = PreStressA(1, 1) * 1000
    #     Psb = PreStressA(2, 1) * 1000
    #     Pstot = Pst + Psb
    #     If NumRows > 2 Then
    #         Psp = PreStressA(3, 1) * 1000
    #         Pstot = Pstot + Psp
    #     End If
    #     If NumRows > 3 Then Apst = PreStressA(4, 1)
    #     If NumRows > 4 Then dpst = PreStressA(5, 1)
    #     If NumRows > 5 Then Pv = PreStressA(6, 1) * 1000
    #     If NumRows > 6 Then Bv = PreStressA(7, 1)
    #     If Bv = 0 Then Bv = W
    #     If NumRows > 7 Then Ep = PreStressA(8, 1)
    #     If Ep = 0 Then Ep = Es
    #     If Pstot > 0 Then
    #         Sigmacp = Pstot / Acp * (Ep - Ec) / Ep
    #     End If
    # End If
    
    
    
    Ros = (100 * Ast / Acp)
    if Ros > 3: Ros = 3
    DFact = (500 / d0) ** (1 / 4)
    if DFact < 0.7:
        DFact = 0.7
    elif DFact > 1.5:
        DFact = 1.5
    
    Sigc = 0.27 / Gammamss * Ros ** (1 / 3) * (Fc) ** (1 / 3)
    Vumax = 0.75 * (Fc) ** 0.5 * W * d0
    Vuc = DFact * Sigc * W * d0
    if PuStar != 0: Vuc = Vuc * (1 + 0.05 * PuStar * 1000 / (W * D))
    Vus = 0.87 * Asv * d0 / S * fysv - 0.4 * W * d0
    if Vus < 0: Vus = 0
    Vu = Vuc + Vus
    if Vu > Vumax: Vu = Vumax

    ResA[0] = Vuc / 1000
    ResA[1] = Vus / 1000
    ResA[2] = Vu / 1000
    ResA[3] = Vumax / 1000
    ResA[4] = VuStar / 2
    ResA[5] = Ros
    ResA[6] = DFact
    ResA[7] = Sigc

    return ResA
    

def ShearCapEC2(UMomin, ShearReo, PuStar, Sign, Offs2, VuStar, MuStar = 0.0, PreStressA = []):    
    # ' Load factors for prestress Cl 4.2.3
    Gammafpmax  = 1.15
    Gammafpmin  = 0.87
    ResA = np.zeros(11)
    
    #    ' Factors for shear Cl 5.3.3.2 (BS 5400)
    if ShearReo.shape[0] > 5:
        Gammamss = ShearReo[5]
        if ShearReo.shape[0] > 7: Fcumax = ShearReo[7]
        if ShearReo.shape[0] > 8: CotTheta = ShearReo[8]
    
    if Gammamss == 0: Gammamss = 1.15
    if Fcumax == 0: Fcumax = 50
    
    W = UMomin[0]
    Fck = UMomin[8]
    if Fck > Fcumax: Fck = Fcumax
    RtFc = Fck ** 0.5
    Gammamc = 1.5
    Fcd = Fck / Gammamc
    Fst = UMomin[9]

    Diast = ShearReo[0]
    Dias = ShearReo[1]
    Nums = ShearReo[2]
    S = ShearReo[3]
    fysv = ShearReo[4]

    Fywd = fysv / Gammamss
    D = UMomin[1]
    Ac = W * D
    Sigmacp = PuStar * 1000 / Ac
    Covt = UMomin[4]
    Covb = UMomin[7]
    Es = UMomin[10]
    if UMomin.shape[0] > 13: Ec = UMomin[13]
        
    if ShearReo.shape[0] > 6: 
        Covs = ShearReo[6] 
    else:
        Covs = Covb
    if Sign >= 0:
        d0 = D - UMomin[5] / 2 - UMomin[7]
        Ast = np.pi * (UMomin[5] / 2) ** 2 * UMomin[6]
    else:
        d0 = D - UMomin[2] / 2 - UMomin[4]
        Ast = np.pi * (UMomin[2] / 2) ** 2 * UMomin[3]
    
    Acp = W * d0
    Uc = (W + D) * 2
    Asvmin = 0.4 * W * S / (0.8 * fysv) # 9.2.2
    
        
    Asv = (2 * (Diast / 2) ** 2 + Nums * (Dias / 2) ** 2) * np.pi
    ResA[8] = Asvmin
    ResA[9] = Asv
    
    # if IsMissing(PreStressA) = False:
    #     if TypeName(PreStressA) = "Range": PreStressA = PreStressA.Value2
    #     NumRows = UBound(PreStressA)
    #     Pst = PreStressA(1, 1) * 1000
    #     Psb = PreStressA(2, 1) * 1000
    #     Pstot = Pst + Psb
    #     if NumRows > 2:
    #         Psp = PreStressA(3, 1) * 1000
    #         Pstot = Pstot + Psp
    #     End if
    #     if NumRows > 3: Apst = PreStressA(4, 1)
    #     if NumRows > 4: dpst = PreStressA(5, 1)
    #     if NumRows > 5: Pv = PreStressA(6, 1) * 1000
    #     if NumRows > 6: Bv = PreStressA(7, 1)
    #     if Bv = 0: Bv = W
    #     if NumRows > 7: Ep = PreStressA(8, 1)
    #     if Ep = 0: Ep = Es
    #     if Pstot > 0:
    #         Sigmacp = Sigmacp + Pstot / Acp * (Ep - Ec) / Ep
    #     End if
    # End if
    if Sigmacp > 0.2 * Fcd: Sigmacp = 0.2 * Fcd
    
    Ros = Ast / Acp
    if Ros > 0.02: Ros = 0.02
    k = 1 + (200 / d0) ** (0.5)
    if k > 2.0: k = 2.0
    k1 = 0.15
    Crdc = 0.18 / Gammamc
    Alphac = 1
    Z = d0 * 0.9
    Nu = 0.6 * (1 - Fck / 250)

    if ShearReo.shape[0] > 8: CotTheta = ShearReo[8]
    if CotTheta == 0:
        Sin2Theta = (Asv * Fywd / (W * S * Nu * Fcd))
        if Sin2Theta < 1:
            CotTheta = ((1 - Sin2Theta) / Sin2Theta) ** 0.5
        else:
            CotTheta = 1.0
        
    if CotTheta < 1:
        CotTheta = 1
    elif CotTheta > 2.5:
        CotTheta = 2.5

    Fcsmin = 0.035 * (k) ** (3 / 2) * RtFc
    Vrdc = (Crdc * k * (100 * Ros * Fck) ** (1 / 3) + k1 * Sigmacp) * W * d0
    Vrdcmin = (Fcsmin + k1 * Sigmacp) * W * d0
    if Vrdc < Vrdcmin: Vrdc = Vrdcmin
    Vrds = Asv / S * Z * Fywd * CotTheta
    Vrdmax = Alphac * W * Z * Nu * Fcd / (CotTheta + (1 / CotTheta)) #' Eqn 6.9
    
    
    if Vrds > Vrdc:
        Vu = Vrds 
    else: Vu = Vrdc
    if Vu > Vrdmax: Vu = Vrdmax

# Additional long. force due to shear (6.2.3(7))
    DelFtd = 0.5 * VuStar * CotTheta
 # Check for maximum moment along beam
    if ShearReo.shape[0] > 9:
        Mmax = ShearReo[9]
        if abs(Mmax - MuStar) > 0:
            MaxDelFtd = abs(Mmax - MuStar) * 1000# / Z
            if MaxDelFtd < DelFtd: DelFtd = MaxDelFtd
 
    ResA[0] = Vrdc / 1000
    ResA[1] = Vrds / 1000
    ResA[2] = Vu / 1000
    ResA[3] = Vrdmax / 1000
    ResA[4] = DelFtd
    ResA[5] = Ros * 100
    ResA[6] = k
    ResA[7] = Vrdc / (W * d0)
    ResA[10] = CotTheta

    return ResA


def CentroidsL(Conc, Reo, Layers, RLayers, Code = 1, Epscuc = 0.0025):
# Dim AstSum As Double, PsMax As Double, PsMaxsum As Double, MsMax As Double, MsMaxsum As Double
# Dim PsMaxc As Double, PsMaxcsum As Double, MsMaxc As Double, MsMaxcsum As Double
# Dim DConcb As Double, Pc As Double, k As Double
# Dim Ast As Double, SDepth As Double
# Dim DCentStt As Double, Dcentstc As Double
# Dim DConct As Double, AConcsum As Double, MAConcsum As Double
# Dim i As Long, j As Long

    AstSum = 0

    # Find layer and cumulative: area, fys, max force, and moment about top face for section defined in layers
    NumReo = Reo.shape[0]
    NumSects = Conc.shape[0]
    PsMaxsum = 0.
    PsMaxcsum = 0.
    MsMaxsum = 0.
    MsMaxcsum = 0. 
    Es = RLayers[0, 3]
    fcu = Conc[0, 5]
    Rfcu = fcu * 0.85  # add correct factor
    Epscu = Conc[0, 6]
    Es = Reo[0, 3]
    for i in range(0,  NumReo):
        if np.isnan(Reo[i, 3]): 
            RLayers[i, 0] = Es 
        else: 
            RLayers[i, 0] = Reo[i, 3]
        Ast = (Reo[i, 1] / 2) ** 2 * np.pi * Reo[i, 2]
        SDepth = Reo[i, 0]
        AstSum = AstSum + Ast
        if np.isnan(Reo[i, 6]): 
            fys == Reo[0, 6]
        else:
            fys = Reo[i, 6]
        
        RLayers[i, 19] = fys
        if np.isnan(Reo[i, 4]):
            RLayers[i, 20] = 0.
        else:
            RLayers[i, 20] = Reo[i, 4] * 1000

        PsMax = Ast * fys
        RLayers[i, 4] = PsMax  # steel force at yield
        PsMaxsum = PsMaxsum + PsMax

        if RLayers[i, 20] != 0: RLayers[i, 18] = RLayers[i, 20] * Reo[i, 2] / (RLayers[i, 0] * Ast)
        if abs(Es * (Epscuc - RLayers[i, 18])) < fys:
            PsMaxc = Ast * Es * (Epscuc - RLayers[1, 18])
        elif (Epscuc - RLayers[i, 18]) > 0:
            PsMaxc = fys * Ast
        else:
            PsMaxc = -fys * Ast

        PsMaxc = PsMaxc - Ast * Rfcu

        PsMaxcsum = PsMaxcsum + PsMaxc

        MsMax = PsMax * SDepth
        MsMaxsum = MsMaxsum + MsMax
        MsMaxc = PsMaxc * SDepth
        MsMaxcsum = MsMaxcsum + MsMaxc

        RLayers[i, 1] = Ast
        RLayers[i, 2] = AstSum
        RLayers[i, 3] = SDepth

        RLayers[i, 5] = PsMaxsum
        RLayers[i, 6] = fys / Es

        if RLayers[i, 6] + RLayers[i, 18] > Epscu:
            RLayers[i, 7] = 0
        else:
            RLayers[i, 7] = 1 - (RLayers[i, 6] + RLayers[i, 18]) / Epscu    # Min depth ratio for elastic steel strain
        
        RLayers[i, 8] = 1 + (RLayers[i, 6] - RLayers[i, 18]) / Epscu    # Max depth ratio for elastic steel strain
        RLayers[i, 9] = Ast * Es * (Epscu - RLayers[i, 18])    # C factor for steel in elastic range
        RLayers[i, 10] = Ast * Es * Epscu * SDepth    # D factor for steel in elastic range
        RLayers[i, 11] = PsMaxc
        RLayers[i, 12] = PsMaxcsum
        RLayers[i, 13] = MsMax
        RLayers[i, 14] = MsMaxsum
        RLayers[i, 15] = MsMaxc
        RLayers[i, 16] = MsMaxcsum

        # For Code = EC2 adjust maximum compression force and moment for reduced compression strain

        if Code == 3:
            RLayers[i, 21] = Epscu2 / RLayers[i, 6] * RLayers[i, 4] - Ast * Rfcu
            if i == 0:
                RLayers[i, 22] = RLayers[i, 21]
            else:
                RLayers[i, 22] = RLayers[i - 1, 22] + RLayers[i, 21]
    

    j = 0

    if PsMaxsum > 0: DCentStt = MsMaxsum / PsMaxsum
    if PsMaxcsum > 0: Dcentstc = MsMaxcsum / PsMaxcsum

    # Find area and centroid of concrete layers

    DConct = 0
    AConcsum = 0
    MAConcsum = 0

    for i in range(0, NumSects):
        DLayer = Conc[i, 0]
        DConct = 0.
        if i > 0: DConct = Layers[i-1, 0]
        DConcb = DConct + DLayer
        Layers[i, 0] = DConcb
        if np.isnan(Conc[i,3]): Conc[i,3] = 0.
        if np.isnan(Conc[i,4]): Conc[i,4] = 0.
        B1 = Conc[i, 1] - Conc[i, 3]
        B2 = Conc[i, 2] - Conc[i, 4]

        MRConc = 1.
        if np.isnan(Conc[i,5]) == False:
            if Conc[i, 5] > 0: MRConc = Conc[i, 5] / Conc[0, 5]

        if MRConc != 1:
            B1 = B1 * MRConc
            B2 = B2 * MRConc
        
        k = (B2 - B1) / DLayer
        Layers[i, 1] = B1
        Layers[i, 2] = B2
        Layers[i, 3] = k
        Layers[i, 4] = (B1 + B2) / 2 * DLayer    # layer area
        AConcsum = AConcsum + Layers[i, 4]
        Layers[i, 5] = AConcsum
        Layers[i, 6] = ((2 * B1 + B2) / (B1 + B2)) * DLayer / 3    # height of centroid from bottom of layer
        if i == 0:
            MAConcsum = Layers[i, 4] * (DConct + Layers[i, 6])
        else:
            MAConcsum = Layers[i - 1, 5] * (Layers[i - 1, 8] + DLayer) + Layers[i, 4] * Layers[i, 6]
        
        Layers[i, 7] = MAConcsum
        Layers[i, 8] = MAConcsum / AConcsum  # Height of combined concrete centroid about base
        if i == 0:
            Layers[i, 9] = 0
        else:
            Layers[i, 9] = Layers[i - 1, 0]
        
        Layers[i, 10] = Layers[i, 0] - Layers[i, 6]
        Layers[i, 11] = Layers[i, 10] * Layers[i, 4]

        # Find layer and total concrete I about base of each layer

    Dref = Layers[NumSects-1, 0] - Layers[NumSects-1, 8]

    # First moment of area and centroid, full section in compression
    # Total compressive force
    Pc = Layers[NumSects-1, 5] * Rfcu
    if Code == 3: 
        Pcomp = Pc + RLayers[NumReo-1, 22] 
    else: 
        Pcomp = Pc + RLayers[NumReo-1, 12]
    # Total moment about top face
    Mcomp = 0

    if Code == 3:
        for i in range(0, NumReo-1):
            Mcomp = Mcomp + RLayers[i, 21] * (RLayers[i, 3])
        Mcomp = Mcomp + Pc * (Layers[NumSects-1, 0] - Layers[NumSects-1, 8])
    else:
        Mcomp = Pc * (Layers[NumSects-1, 0] - Layers[NumSects-1, 8]) + RLayers[NumReo-1, 16]

    DrefComp = Mcomp / Pcomp
    Mcompc = Pcomp * (Dref - DrefComp)
    return Pcomp, Mcomp, Dref


@xl_func
@xl_arg('Conc', 'numpy_array<float_nan>')
@xl_arg('Reo', 'numpy_array<float_nan>')
@xl_arg('Out', 'int')
@xl_return('numpy_array')
def py_CentroidsL(Conc, Reo, Code = 1, Out = 1, Epscuc = 0.0025):
    NumSects = Conc.shape[0]
    NumReo = Reo.shape[0]
    Layers = np.zeros((NumSects, 12))
    RLayers = np.zeros((NumReo, 23))
    Pcomp, Mcomp = CentroidsL(Conc, Reo, Layers, RLayers, Code, Epscuc)
    if Out == 1:
        return Layers
    elif Out == 2:
        return RLayers
    else:
        return np.array([Pcomp, Mcomp, Dref])

@xl_func
@xl_arg('ConcA', 'numpy_array<float>')
@xl_arg('Reo', 'numpy_array<float>')
@xl_arg('Loads', 'numpy_array<float>')
@xl_arg('UnitsA', 'numpy_array<var>')
@xl_arg('Out_Index', 'int')
@xl_arg('Out_Index2', 'int')
@xl_arg('CodeRange', 'numpy_array<var>', ndim = 1)
@xl_arg('NAAng', 'float')
@xl_return('numpy_array<var>')
def py_UmomBiax(ConcA, Reo, Loads, CodeRange = '', UnitsA = '', Out_Index = 5, Out_Index2 = 0, NAAng = 0.):
    ASEpscu = 0.003
    PSTotal = 0.
    NumSects = ConcA.shape[0]
    NumReo = Reo.shape[0]

        
    Code = CodeRange[0]
# ACI stress block factors if stress in ksi
    # ACI units need checking
    if Code == 7:
        return np.array(["ACI code not currently supported"])
    
    # if Code == 7 and (UnitsA[1, 0] == "ksi" or UnitsA[1, 0] == "psi"):
    #         G = 0.85
    #         Fcu = ConcA[0, 2]
    #         if UnitsA[1, 0] == "psi": Fcu = Fcu / 1000
    #         if Fcu > 4:
    #             G = G - 0.05 * (Fcu - 4)
    #             if G < 0.65: G = 0.65
            
    # Set units
    # if Units = 0: Force in kN, Moment kNm, eccentricity m, concrete and steel dimensions mm
    # if Units = 1: any consistent units
    # else: any recognised units
    
    if type(UnitsA) == str:
        UnitsA = np.zeros((4, 1))
        UnitsA[0, 0] = 0
        FactA = np.zeros(4)
        FactA[:] = 1000., 1., 1000000., 1.
    else:
        ForceUnitA = np.empty((1, 2), dtype=object)
        StressUnitA = np.empty((1, 2), dtype=object)
        MomUnitA = np.empty((1, 2), dtype=object)
        LunitA = np.empty((1, 2), dtype=object)
        UnitsA2 = np.empty((4,2), dtype = object)
        UnitsA2[:, 0] = 1.
        UnitsA2[:, 1] = UnitsA[:,0] 

        FactA = ConvertUnitsC(UnitsA2, ConcA, Reo, Loads)
        # FactA = np.copy(FactA)
    Forcefact = FactA[0] #1000.
    StressFact = FactA[1] #1.
    MomFact = FactA[2] #1000000.
    LFact = FactA[3] #1.
    # return FactA
    # if LFact != 1:        
    #     ConcA[:, 0:2] = ConcA[:, 0:2] * LFact
    #     Reo[:, 0:4] = Reo[:, 0:4] * LFact
    #     Reo[:, 5] = Reo[:, 5] * LFact

    # if StressFact != 1:
    #     ConcA[:, 2] = ConcA[:, 2] * StressFact
    #     Reo[:, 6] = Reo[:, 6] * StressFact
    #     Reo[:, 8] = Reo[:, 8] * StressFact
    
    # if Forcefact != 1:
    #     Reo[:, 7] = Reo[:, 7] * Forcefact
    #     Loads[0, 0] = Loads[0, 0] * Forcefact
    
    # if MomFact != 1:
    #     Loads[0, 1] = Loads[0, 1] * MomFact
    #     Loads[0, 2] = Loads[0, 2] * MomFact
    
    
    # ForceUnitA[0,1] = 'kN'
    # StressUnitA[0,1] = 'MPa'
    # MomUnitA[0,1] = 'kNm'
    # LunitA[0,1] = 'mm' 

    Axin = Loads[0, 0]
    MX = Loads[0, 1]
    MY = Loads[0, 2]
    if NAAng == 0: NAAng = Loads[0, 3] # * pi / 180
    if abs(NAAng) == 90 or abs(NAAng) == 270: NAAng -= 1E-6
    NAangr = NAAng * np.pi / 180

    if type(CodeRange) == str:
        Code = 1
    else:
        Code = CodeRange[0]
        if Code == 0: Code = 1

    Epscuc = 0.0025

    

    # Find concrete centroid
    # Rotate concrete and reo coordinates about centroid so NA is parallel with X axis

    ConcSP = SecProp(ConcA)
    
    CCentXY = np.zeros((1, 2))
    CCentXY[0, 0] = ConcSP[2] / ConcSP[0]
    CCentXY[0, 1] = ConcSP[1] / ConcSP[0]
    
    
    ConcXYR = RotateC(ConcA, -NAangr, CCentXY, 3)
    MaxY = ConcXYR[0, 1]
    nrows = ConcXYR.shape[0]
    if Out_Index == 20: 
        return ConcXYR
    # elif Out_Index == 21:
    #     return CCentXY
    elif Out_Index == 22:
        return NAangr
    elif Out_Index == 23:
        return ConcA
    
    # ConcXYR2 = np.zeros((nrows, 5))
    # ConcXYR2[:,:-1] = ConcXYR
    # ConcXYR2[:,4] = range(1, nrows+1)
    for i in range(1, nrows):
        if ConcXYR[i, 1] > MaxY: MaxY = ConcXYR[i, 1]
    
    ConcHIP = HIP_2(ConcXYR)
    
    ConcAR = HIP2Trap(ConcHIP, ConcA)
    
    ReoXYA = ReoXY(Reo)
    ReoXYR = ReoXYA    
    ReoXYR = RotateC(ReoXYA, -NAangr, CCentXY, 3)
    
    if Out_Index == 18:
        return ConcHIP
    elif Out_Index == 19:
        return ConcAR
    if Out_Index == 17:
        return ReoXYR  
    


        
    NumSects = ConcAR.shape[0]
    NumReo = ReoXYR.shape[0]
    NumLayers = NumSects + NumReo - 2


    RLayers = np.zeros((NumReo, 23))
    Layers = np.zeros((NumSects, 19))
    LStressA = np.zeros((NumReo, 1))
    LForceA = np.zeros((NumReo + 1, 1))

    gaxin = Axin

    Es = Reo[0, 6]
    fys = Reo[0, 8]
    n = 0
    
    if Code == 3:
        if type(CodeRange) == np.ndarray:
            if CodeRange[1] is None: CodeRange[1] = 0
            if CodeRange[1] == 0: 
                RFst = 1/1.15 
            else: 
                RFst = CodeRange[1]/1.15
        else:
            RFst = 1/1.15

        fys = fys * RFst
        #Es = Es/RFst
        for i in range(0, NumReo):
            #ReoXYR[i,3] = ReoXYR[i,3] / RFst
            if ReoXYR[i, 5] == 0: 
                ReoXYR[i, 5] = fys 
            else: 
                ReoXYR[i, 5] = ReoXYR[i, 5] * RFst
    Fcu = ConcA[0, 2]
    
    if type(CodeRange) == np.ndarray: Epscu = CodeRange[3]   #ConcA(1, 4)

    if Code > 3 and Code != 7:
        return np.array(["Code " + Code + " not currently supported"])
        
    Epscu2 = 0.
    Rfcumax = 0.

    if Code <= 2:
        RFfcumax = 1. - 0.003 * Fcu
        if RFfcumax < 0.72: RFfcumax = 0.72
        if RFfcumax > 0.85: RFfcumax = 0.85
        Rfcumax = RFfcumax * Fcu
    if Code == 1:
        RFfcu = 0.85 - 0.0015 * Fcu
        if RFfcu < 0.67: RFfcu = 0.67
        
        G = 0.97 - 0.0025 * Fcu
        if G < 0.67: G = 0.67
        Epscu = ASEpscu
        
    elif Code == 2:
        RFfcu = 1. - 0.003 * Fcu
        if RFfcu < 0.67: RFfcu = 0.67
        if RFfcu > 0.85: RFfcu = 0.85
        
        G = 1.05 - 0.007 * Fcu
        if G > 0.85:
            G = 0.85
        elif G < 0.67:
            G = 0.67
        
        Epscu = ASEpscu
    elif Code == 3:
        if type(CodeRange) == np.ndarray:
            if CodeRange[2] is None: CodeRange[2] = 0
            if CodeRange[2] == 0: 
                RFfcu = 1 / 1.5 
            else: 
                RFfcu = CodeRange[2] / 1.5
        else:
            RFfcu = 1 / 1.5

        ECFactA = py_EC2Props(Fcu, 28)
        Epscu = ECFactA[4]
        if type(CodeRange) == np.ndarray: 
            if CodeRange[5] is None:
                n = ECFactA[7]
            else:
                n = CodeRange[5]
        if CodeRange[6] is None:
            if n == 1:
                Eps2 = ECFactA[8]
            else:
                Eps2 = ECFactA[5]
        else:
            if CodeRange[6] > 0:
                Eps2 = CodeRange[6]
            else:    
                if n == 1:
                    Eps2 = ECFactA[8]
                else:
                    Eps2 = ECFactA[5]
        if n == 0:
            # Eps2 = ECFactA[8]
            ECFactA = ECFact(Fcu, RFfcu)
            Epscu2 = ECFactA[0]
            G = ECFactA[2]
            Rfcu = ECFactA[3]
            Rfcumax = Fcu * RFfcu
        else:
            Epscu2 = 0.
            try:
                if CodeRange[3] > 0:
                    Epscu2 = CodeRange[3]
            except:
                pass
            if Epscu2 == 0.:
                if n == 1:
                    Epscu2 = ECFactA[9]
                else:    
                    Epscu2 = ECFactA[6]
            G = (Epscu2-Eps2)/Epscu2
            Rfcu = Fcu * RFfcu
            Rfcumax = Rfcu
    elif Code == 7:
        
        RFfcu = 0.85
        Epscu = 0.003
        
        if (UnitsA[1] != "ksi" and UnitsA[1] != "psi"):
            G = 0.85
            if Fcu > 28:
                G = G - 0.05 * (Fcu - 28) / 7
                if G < 0.65: G = 0.65
    if Code != 3: 
        Rfcu = Fcu * RFfcu
        Eps2 = 0
    if Out_Index == 28: return np.array([RFfcu, n, Eps2, Epscu2, G])
    # Find section properties for each layer
    
    
    Pcomp, Mcomp, Mcompc, Dref, DrefComp = CentroidsU(ConcAR, ReoXYR, Layers, RLayers, Epscu, Rfcu, Rfcumax, Code, Epscuc, MaxY, n, Eps2) 
    
    # Calculate axial force

    gaxin = gaxin + PSTotal
    Phic = 0.
        # Find Nub and phi
    NubA, gaxin = Nub(Layers, RLayers, CodeRange, Phic, fys, Epscu, G, Rfcu, gaxin)
    Phi = NubA[4, 0]
    Phi0 = NubA[5, 0]
    Phic = NubA[6, 0]
    if Code == 3:
        Phi = 1
        Phic = 1    
        # Phiax = 1
    if Out_Index == 14: return NubA
    # Find layer containing NA: NA depth    

    NALayer, MaxPA = FindNALayerU(Layers, RLayers, gaxin, Code, n, Rfcu, Dref, G, Epscu, Epscu2, Eps2)
    MaxPA[0,0] = Pcomp
 #   if n == 0: NALayer, MaxPA = FindNALayerP(Layers, RLayers, gaxin, Code, Rfcu, Dref, Eps2, Epscu2, Epscuc)
    if gaxin > Pcomp:  # MaxPA[0, 0]: 
        return np.array(['Applied axial load exceeds compressive capacity'])
    elif gaxin < -RLayers[-1, 5]:
        return np.array(['Applied axial load exceeds tensile capacity'])

        # Find XmomA 
    XmomA = FindNAU(Layers, RLayers, NALayer, LForceA, G, Rfcu, gaxin, Dref, DrefComp, Epscu, Code, MaxPA, n)
    
        # Find P, Mx and My for x = d
    x = Layers[-1,0]
    Dccomp = x * G
    ConcSP0 = SecPropH(ConcHIP, InTrap = True)
    Xc0 = ConcSP0[6]
    Yc0 = ConcSP0[7]
    ConcTrim = Trim2SB(ConcHIP, Dccomp)        
    ConcSP = SecPropH(ConcTrim, InTrap = True)
    RnfAct = RnfActXY(ReoXYR, CCentXY[0, 0], CCentXY[0, 1], MaxY, Epscu, x, Dccomp, Rfcu, G)
    Xc = ConcSP[6]
    Yc = ConcSP[7]
    XmomA[16] = ConcSP[0] * Rfcu * (Yc - Yc0) #(x-Dref))     # MX conc
    XmomA[17] = RnfAct[0, 1]    # MX reo
    XmomA[18] = XmomA[16] + XmomA[17]
    XmomA[19] = ConcSP[0] * Rfcu * (Xc - Xc0)    # MY conc
    XmomA[20] = RnfAct[1, 1]    # MY reo
    XmomA[21] = XmomA[19] + XmomA[20]    # Total MY
    Pd = ConcSP[0] * Rfcu + RnfAct[0,0]
    XmomA[22] = Pd

    ResMom = np.zeros((2, 2))
    if gaxin > Pd and (Code != 3 or (Code == 3 and n == 0)):  # NALayer >= NumSects
        XmomA = XGTD(XmomA, Layers, MaxPA, gaxin, Rfcumax)
        ResMom[0,0] = XmomA[12]
        ResMom[0,1] = XmomA[11]
        if NAangr != 0: XmomA = Rotate(XmomA, NAangr, 3)
    else:
    # return XmomA
        if type(XmomA) == str:
            return np.array([XmomA])
        
        x = XmomA[0]
        Dccomp = XmomA[1]
        if Dccomp == 0: Dccomp = Layers[NumSects-1, 0]
        XRef = 0
        
        if n > 0:
            Func = "CheckForceP"
            axfun = globals()[Func]
            MinX = .01
            # MaxX = Dref * 2 * (Epscu2/(Epscu2-Eps2))
            MaxX = 1000000.
            args = (ConcAR, ReoXYR, Dref, XRef, Rfcu, n, Eps2, Epscu2, Epscuc, 0, 3, gaxin)
            DNA = sopt.brentq(axfun, MinX, MaxX, args)
            
            XRef = CCentXY[0, 0]
            if Out_Index < 1:
                Out = -Out_Index
            else:
                Out = 2

            res = CheckForceP(DNA, ConcAR, ReoXYR, Dref, XRef, Rfcu, n, Eps2, Epscu2, Epscuc, 1., Out, 0)  #np.array([DNA, gaxin])
            if Out_Index < 0:
                return np.array(res)
            # if Out_Index < 6:
            #     return np.array(res) #np.array([DNA, res[2]/1000, Rfcu, Dref])  #np.array(res) #
            Dccomp = res[6]
            x = Dccomp
            try:
                XmomA[0] = x
                XmomA[1] = Dccomp
                XmomA[4] = Dref
                XmomA[6] = res[0]
                XmomA[7] = res[3]
                XmomA[8] = res[1]
                XmomA[9] = res[4]
                XmomA[10] = res[2]
                XmomA[11] = res[5]
                XmomA[16] = res[7]
                XmomA[17] = res[8]
                XmomA[18] = res[9]
            except:
                pass
            # return XmomA
            if Out_Index == 19:    
                return ConcAR
            elif Out_Index == 21:
                return ReoXYR  
            elif Out_Index == 17 or Out_Index == 26:
                ConcTrim = Trim2SB(ConcHIP, Dccomp)    
        else:
            ConcTrim = Trim2SB(ConcHIP, Dccomp)
            
            ConcSP = SecPropH(ConcTrim, InTrap = True)
            
            
            RnfAct = RnfActXY(ReoXYR, CCentXY[0, 0], CCentXY[0, 1], MaxY, Epscu, x, Dccomp, Rfcu, G)
            # if Out_Index == 2:
            #     return RnfAct
            XmomA[16] = ConcSP[2] * Rfcu    # MY conc
            XmomA[17] = RnfAct[1, 1]    # MY reo
            XmomA[18] = XmomA[16] + RnfAct[1, 1]    # Total MY
        

        #  Rotate local moments back to global axes
        # Columns: 0 = X, 1 = Y
        # Rows: 0 = Concrete, 1 = Steel
        MomEcc = np.zeros((2, 2))
        MomEcc[0, 0] = XmomA[16]/XmomA[6]
        if n == 0: MomEcc[0,0] = MomEcc[0,0] - CCentXY[0, 0] #ConcSP[6] 
        if Code == 3:
            MomEcc[1, 0] = XmomA[17]/ XmomA[8] #RnfAct[1, 2]
            MomEcc[0, 1] = XmomA[7]/XmomA[6] #ConcSP[7] - CCentXY[0, 1]
            MomEcc[1, 1] =  XmomA[9]/ XmomA[8] #RnfAct[0, 2]
        else:
            MomEcc[1, 0] = RnfAct[1, 2]
            MomEcc[0, 1] = ConcSP[7] - CCentXY[0, 1]
            MomEcc[1, 1] =  RnfAct[0, 2]
        
        MomEcc = Rotate(MomEcc, NAangr, 3)
        if Out_Index == 22:
            return MomEcc
            
        ResMom[0, 0] = XmomA[6] * MomEcc[0, 0]
        ResMom[0, 1] = XmomA[6] * MomEcc[0, 1]
        
        if Code != 3:
            ResMom[1, 0] = RnfAct[0,0] * MomEcc[1, 0]  
            ResMom[1, 1] = RnfAct[0,0] * MomEcc[1, 1]  
        else:
            ResMom[1, 0] = XmomA[8] * MomEcc[1, 0]
            ResMom[1, 1] = XmomA[8] * MomEcc[1, 1]

        if Out_Index == 23:
            return ResMom

    if Out_Index == 24:
        return ConcSP
    elif Out_Index == 25:
        return RnfAct
    elif Out_Index == 26:
        # return coordinates of base of stress block for all segments
        NACoord = NAXY(ConcTrim, NAangr, CCentXY)
        return NACoord
    
    if Code == 7:
        if type(CodeRange) == np.ndarray:
            Phit = CodeRange[1]
            Phic = CodeRange[2]
        
        if Phit == None: Phit = ACIPhit
        if Phic == None: Phic = ACIPhic
        Phi0 = Phit

        Epstmax = Epscu * (RLayers[0, 3] - x) / x
        Phiax = Phi
        Phi = Phit - (Phit - Phic) * (0.005 - Epstmax) / 0.003
        if Phi > Phit: Phi = Phit
        if Phi < Phic: Phi = Phic

    #Form output arrays

    # if TFace = 0: MomFact = -MomFact
    if Out_Index > 14:
        if LFact != 1:
            for i in range(0, ReoXYA.shape[0]):
                ReoXYA[i, 0] = ReoXYA[i, 0] / LFact
                ReoXYA[i, 1] = ReoXYA[i, 1] / LFact
            
            # For i = 1 To UBound(ConcXYR)
            #     ConcXYR(i, 1) = ConcXYR(i, 1) / LFact
            #     ConcXYR(i, 2) = ConcXYR(i, 2) / LFact
            # Next i
            ConcXYR[:, 0:2] = ConcXYR[:, 0:2]/LFact
            # For i = 1 To UBound(ConcTrim)
            #     ConcTrim(i, 1) = ConcTrim(i, 1) / LFact
            #     For j = 3 To UBound(ConcTrim, 2)
            #         ConcTrim(i, j) = ConcTrim(i, j) / LFact
            #     Next j
            # Next i
            ConcTrim[:, 0] = ConcTrim[:, 0] / LFact
            ConcTrim[:, 2:] = ConcTrim[:, 2:] / LFact
        if Out_Index == 17: return ConcTrim

    if Out_Index == 1:
        ResA = np.zeros((3, 2), dtype = object)
        ResA[0, 0] = XmomA[6] * Phi / Forcefact
        ResA[1, 0] = XmomA[8] * Phi / Forcefact
        ResA[2, 0] = XmomA[10] * Phi / Forcefact

        for i in range(0, 3):
            ResA[i, 1] = UnitsA[0,0]
    elif Out_Index == 15:
        ResA = Layers
    elif Out_Index == 16:
        ResA = ConcSP

    elif Out_Index == 2:
        ResA = np.zeros((8, 2), dtype = object)
        ResA[0, 0] = ResMom[0, 1] * Phi / MomFact
        ResA[2, 0] = ResMom[1, 1] * Phi / MomFact
        ResA[4, 0] = ResA[0, 0] + ResA[2, 0]
        ResA[1, 0] = ResMom[0, 0] * Phi / MomFact
        ResA[3, 0] = ResMom[1, 0] * Phi / MomFact
        ResA[5, 0] = ResA[1, 0] + ResA[3, 0]
        ResA[6, 0] = (ResA[4, 0] ** 2 + ResA[5, 0] ** 2) ** 0.5
        ResA[7, 0] = atan2(-ResA[5, 0], ResA[4, 0]) * 180 / np.pi

        ResA[0:7, 1] = UnitsA[2, 0]
        ResA[7, 1] = "degrees"
    elif Out_Index == 20:
        ResA = ConcXYR

    elif Out_Index == 3:
        ResA = np.zeros((3, 2), dtype = object)
        ResA[0, 0] = XmomA[6] / Forcefact
        ResA[1, 0] = XmomA[8] / Forcefact
        ResA[2, 0] = XmomA[10] / Forcefact

        ResA[:, 1] = UnitsA[0, 0]
        
    elif Out_Index == 30:
        ResA = ReoXYA
    elif Out_Index == 4:
        ResA = np.zeros((10, 2), dtype = object)

        ResA[0, 0] = ResMom[0, 1] / MomFact
        ResA[2, 0] = ResMom[1, 1] / MomFact
        ResA[4, 0] = ResA[0, 0] + ResA[2, 0]
        ResA[1, 0] = ResMom[0, 0] / MomFact
        ResA[3, 0] = ResMom[1, 0] / MomFact
        ResA[5, 0] = ResA[1, 0] + ResA[3, 0]
        ResA[6, 0] = (ResA[4, 0] ** 2 + ResA[5, 0] ** 2) ** 0.5
        ResA[7, 0] = np.arctan2(-ResA[5, 0], ResA[4, 0]) * 180 / np.pi
        ResA[8, 0] = ((ResA[4, 0] * MomFact) / XmomA[10]) / LFact
        ResA[9, 0] = ((ResA[5, 0] * MomFact) / XmomA[10]) / LFact
        
        ResA[0:7, 1] = UnitsA[2, 0]
        ResA[7, 1] = "degrees"
        ResA[8, 1] = UnitsA[3, 0]
        ResA[9, 1] = UnitsA[3, 0]

    elif Out_Index == 5:
        ResA = np.zeros((9, 2), dtype = object)

        ResA[0, 0] = x / LFact
        ResA[1, 0] = Dccomp / LFact
        # ResA(3, 1) = ku0
        ResA[3, 0] = Phi0
        ResA[4, 0] = Phi
        ResA[5, 0] = Phic
        ResA[6, 0] = CCentXY[0, 0] / LFact
        ResA[7, 0] = CCentXY[0, 1] / LFact
        ResA[8, 0] = Rfcu

        ResA[0:2, 1] = UnitsA[3, 0]
        ResA[6:8, 1] = UnitsA[3, 0]

        ResA[2:6, 1] = ""
        ResA[8, 1] = UnitsA[1, 0]

    elif Out_Index == 6:
        ResA = np.zeros((11, 2), dtype = object)

        ResA[0, 0] = NubA[1, 0] / Forcefact
        ResA[1, 0] = NubA[2, 0] / Forcefact
        ResA[2, 0] = NubA[3, 0] / Forcefact
        ResA[3, 0] = NubA[0, 0] / LFact
        ResA[4, 0] = NubA[0, 0] / RLayers[-1, 3]
        ResA[5, 0] = G
        if Code != 3:
            ResA[6, 0] = Pcomp / Forcefact * Phic
            ResA[7, 0] = Mcompc / MomFact * Phic
            ResA[8, 0] = MaxPA[11, 0] * Phic / Forcefact
            ResA[9, 0] = MaxPA[12, 0] * Phic / MomFact
            ResA[0:3, 1] = UnitsA[0, 0]
            ResA[3, 1] = UnitsA[3, 0]
        else:
            ResA[6, 0] = Pcomp / Forcefact
            ResA[7, 0] = Mcompc / MomFact
            if n == 0:
                ResA[8, 0] = MaxPA[11, 0] / Forcefact
                ResA[9, 0] = MaxPA[12, 0] / MomFact
            else:
                ResA[8, 0] = MaxPA[7, 0] / Forcefact
                ResA[9, 0] = MaxPA[8, 0] / MomFact
            ResA[0:4, 1] = ""

        ResA[4:6, 1] = ""

        ResA[6, 1] = UnitsA[0, 0]
        ResA[8, 1] = UnitsA[0, 0]
        ResA[7, 1] = UnitsA[2, 0]
        ResA[9, 1] = UnitsA[2, 0]

        if Code == 7:
            if Phic >= 0.7:
                ResA[10, 0] = ResA[6, 0] * Phic * 0.85
            else:
                ResA[10, 0] = ResA[6, 0] * Phic * 0.8
            ResA[10, 1] = UnitsA[0, 0]
        else:
            ResA[10, 0] = ""
            ResA[10, 1] = ""


    elif Out_Index == 7:
        ResA = np.zeros((17, NumSects + 1), dtype=object)

        for i in range(0, 3):
            ResA[i, 0] = UnitsA[3, 0]
            for j in range(0, NumSects):
                ResA[i, j + 1] = Layers[j, i] / LFact
        i = i+1
        ResA[i, 0] = ""
        for j in range(0, NumSects):
            ResA[i, j + 1] = Layers[j, i]

        for i in range(4, 6):
            ResA[i, 0] = UnitsA[3, 0] + '2'
            for j in range(0, NumSects):
                ResA[i, j + 1] = Layers[j, i] / LFact ** 2

        for i in range(6, 10):
            ResA[i, 0] = UnitsA[3, 0]
            for j in range(0, NumSects):
                ResA[i, j + 1] = Layers[j, i]
        i = i+1

        ResA[i, 0] = UnitsA[3, 0] + '3'
        ResA[i + 1, 0] = UnitsA[2, 0]
        for j in range(0, NumSects):
            ResA[i, j + 1] = Layers[j, i] / LFact ** 3
            ResA[i + 1, j + 1] = Layers[j, i + 1] / MomFact


    elif Out_Index == 8:
        ResA = np.zeros((23, NumReo + 1), dtype=object)

        ResA[0, 0] = UnitsA[1, 0]
        for j in range(0, NumReo):
            ResA[0, j + 1] = RLayers[j, 0] / StressFact

        for i in range(1, 3):
            ResA[i, 0] = UnitsA[3, 0] + '2'
            for j in range(0, NumReo):
                ResA[i, j + 1] = RLayers[j, i] / LFact ** 2
        i = i+1
        ResA[i, 0] = UnitsA[3, 0]
        for j in range(0, NumReo):
            ResA[i, j + 1] = RLayers[j, i] / LFact

        for i in range(4, 6):
            ResA[i, 0] = UnitsA[0, 0]
            for j in range(0, NumReo):
                ResA[i, j + 1] = RLayers[j, i] / Forcefact
        i = i+1
        ResA[i, 0] = ''
        for j in range(0, NumReo):
            ResA[i, j + 1] = RLayers[j, i]

        for i in range(7, 9):
            ResA[i, 0] = UnitsA[3, 0]
            for j in range(0, NumReo):
                ResA[i, j + 1] = RLayers[j, i] / LFact

        for i in range(9, 11):
            ResA[i, 0] = ''
            for j in range(0, NumReo):
                ResA[i, j + 1] = RLayers[j, i]

        for i in range(11, 13):
            ResA[i, 0] = UnitsA[0, 0]
            for j in range(0, NumReo):
                ResA[i, j + 1] = RLayers[j, i] / Forcefact

        for i in range(13, 17):
            ResA[i, 0] = UnitsA[3, 0] + '3'
            for j in range(0, NumReo):
                ResA[i, j + 1] = RLayers[j, i] / LFact ** 3
        i = i+1

        ResA[i, 0] = UnitsA[0, 0]
        for j in range(0, NumReo):
                ResA[i, j + 1] = RLayers[j, i] / Forcefact
        i = i + 1
        
        ResA[i, 0] = ''
        for j in range(0, NumReo):
                ResA[i, j + 1] = RLayers[j, i]
        i = i + 1

        ResA[i, 0] = UnitsA[1, 0]
        for j in range(0, NumReo):
                ResA[i, j + 1] = RLayers[j, i]

        for i in range(20, 23):
            ResA[i, 0] = UnitsA[0, 0]
            for j in range(0, NumReo):
                    ResA[i, j + 1] = RLayers[j, i] / Forcefact

    elif Out_Index == 9:
        ResA = np.zeros((LForceA.shape[0], 2), dtype = object)
        if n == 0:
            # for i in range(0, LForceA.shape[0]):
            ResA[:, 1] = UnitsA[0, 0]
            ResA[:, 0] = LForceA[:, 0] / Forcefact
        else:
            ResA[1:NumReo+1, 0] = ReoXYR[:, 7] / Forcefact
            ResA[0, 0] = sum(ResA[1:NumReo+1, 0])
   
    elif Out_Index == 10:
        ResA = XmomA
    elif Out_Index == 11:
        ResA = MaxPA
    elif Out_Index == 12:
        return Layers
    elif Out_Index == 13:
            return RLayers
    elif Out_Index == 21: 
        return ReoXYR
    elif Out_Index == 27: 
        return LForceA

    if Out_Index2 > 0:
        OutLine = np.zeros((1, 2), dtype=object)
        OutLine[0, 0] = ResA[Out_Index2-1, 0]
        OutLine[0, 1] = ResA[Out_Index2-1, 1]
        return OutLine
    else:
        try:
            return ResA
        except:
            return

@xl_func
@xl_arg('ConcA', 'numpy_array<float>')
@xl_arg('Reo', 'numpy_array<float>')
@xl_arg('AxLoads', 'numpy_column<float>')
@xl_arg('MomLoads', 'numpy_array<float>')
@xl_arg('CodeRange', 'numpy_array<var>', ndim = 1)
@xl_arg('UnitsA', 'numpy_array<var>')
@xl_arg('Out_Index', 'int')
@xl_arg('Out_Index2', 'int')
@xl_arg('NAAng', 'numpy_array<float>', ndim = 1)
@xl_return('numpy_array<var>')
def py_UmomBiaxA(ConcA, Reo, AxLoads, MomLoads, CodeRange = '', UnitsA = '', Out_Index = 5, Out_Index2 = 0, NAAng = ''):
    Numloads = AxLoads.shape[0]
    Nummoms = MomLoads.shape[0]
    if Nummoms > 1 and Nummoms != Numloads: return np.array([' Moments array must be a single row or same length as axial loads array'])
    if type(NAAng) == np.ndarray:
        Numangs = NAAng.shape[0]
    else:
        Numangs = 1

    Loads = np.zeros((1, 4))
    ResA = np.zeros((Numloads, Numangs), dtype = object)
    if Numangs == 1:
        Loads[0, 3] = MomLoads[0, 2] 
    
    for i in range(0, Numloads):
        Loads[0, 0] = AxLoads[i]
        if Nummoms > i:
            Loads[0, 1:2] = MomLoads[i, 0:1]
            if Numangs == 1: Loads[0, 3] = MomLoads[i, 2]

        for j in range(0, Numangs):
            if Numangs > 1: Loads[0, 3] = NAAng[j]
    #py_UmomBiax(ConcA, Reo, Loads, CodeRange = '', UnitsA = '', Out_Index = 5, Out_Index2 = 0, NAAng = 0.):
            # rtn = [ConcA, Reo, Loads, CodeRange, UnitsA]
            # return rtn[Out_Index]
            ConcA2 = np.copy(ConcA)
            Reo2 = np.copy(Reo)
            Loads2 = np.copy(Loads)
            CodeRange2 = np.array(CodeRange, dtype = object)            
            res = py_UmomBiax(ConcA2, Reo2, Loads2, CodeRange2, UnitsA, Out_Index, Out_Index2)
            if len(res.shape) == 2:
                ResA[i,j] = res[0, 0]
            else:
                ResA[i,j] = res[0]

    return ResA
        


@xl_func()
def HIP2Trap(DatRange, ConcA):
# Dim NumSects As Long, TrapOut() As Double, i As Long, m As Long, NumSeg As Long, B1 As Double, B2 As Double, j As Long, Row As Long

    NumSects = int(DatRange.shape[0] / 2)
    TrapOut = np.zeros((NumSects, 10))
    #TrapOut Colums:
    # 0: Layer height
    # 1: Top width
    # 2: Bottom width
    # 3: Layer fcu
    # 4: Top centroid x
    # 5: Bottom centroid x
    # 6: k = change in width/height
    # 7: k2 = change in centroid x/height

    for i in range(NumSects, 0, -1):
        m = (i-1) * 2
        Row = NumSects - i
        TrapOut[Row, 0] = DatRange[m + 1, 0] - DatRange[m, 0]
        TrapOut[Row, 9] = DatRange[m + 1, 0]
        NumSeg = int(DatRange[m, 1])+1
        B1 = 0.
        B2 = 0.
        B1x = 0.
        B2x = 0.
        for j in range(0, NumSeg, 2):
            B = abs(DatRange[m, j + 3] - DatRange[m, j + 2])
            B1 = B1 + B
            B1x = B1x + B*(DatRange[m, j + 3] + DatRange[m, j + 2])/2
            B = abs(DatRange[m + 1, j + 3] - DatRange[m + 1, j + 2])
            B2 = B2 + B
            B2x = B2x + B*(DatRange[m + 1, j + 3] + DatRange[m + 1, j + 2])/2
        TrapOut[Row, 1] = B2
        TrapOut[Row, 2] = B1

        if B2 > 0:
            TrapOut[Row, 4] = B2x/B2
        else:
            TrapOut[Row, 4] = (DatRange[m + 1, j + 3] + DatRange[m + 1, 2])/2
        if B1 > 0:
            TrapOut[Row, 5] = B1x/B1
        else:
            TrapOut[Row, 5] = (DatRange[m, j + 3] + DatRange[m, 2])/2
     
        TrapOut[:, 3] = ConcA[0, 2]
        if B1 == B2:
            TrapOut[Row, 6] = 0. 
        else:
            TrapOut[Row, 6] = (B1-B2)/TrapOut[Row, 0]

        TrapOut[Row, 7] = (TrapOut[Row, 5]- TrapOut[Row, 4])/TrapOut[Row, 0]
    for i in range(0, NumSects-1):
        TrapOut[i+1, 8] = TrapOut[i, 8] + TrapOut[i, 0]
    return TrapOut


def ReoXY(ReoList1):
# Dim NumRRows As Long, NumReo As Long, ReoCoord() As Double, i As Long, j As Long, k As Long, n As Long
# Dim NReo As Long, Xspace As Double, XStart As Double, YStart As Double, YSpace As Double
    ReoList = np.copy(ReoList1)
    NumRRows = ReoList.shape[0]
    NumReo = 0
    for i in range(0, NumRRows):
        if ReoList[i, 4] == 0: ReoList[i, 4] = 1
        NumReo = NumReo + int(ReoList[i, 4])

    ReoCoord = np.zeros((NumReo, 9))

    n = 0
    for i in range(0, NumRRows):
        NReo = int(ReoList[i, 4])
        XStart = ReoList[i, 0]
        YStart = ReoList[i, 1]
        Area = (ReoList[i, 5]**2) * np.pi/4
        if i > 0:
            if ReoList[i, 6] == 0: ReoList[i, 6] = ReoList[i-1, 6]
            if ReoList[i, 8] == 0: ReoList[i, 8] = ReoList[i-1, 8]

        if NReo > 1:
            Xspace = (ReoList[i, 2] - ReoList[i, 0]) / (NReo - 1)
            YSpace = (ReoList[i, 3] - ReoList[i, 1]) / (NReo - 1)

        for j in range(0, NReo):
            ReoCoord[n + j, 0] = XStart + Xspace * j
            ReoCoord[n + j, 1] = YStart + YSpace * j
            for k in range(2, 6):
                ReoCoord[n + j, k] = ReoList[i, k + 3]
            ReoCoord[n + j, 6] = Area
        n = n + j + 1
    return ReoCoord


def FindNALayerU(Layers, RLayers, gaxin, Code, n, Rfcu, Dref, G, Epscu, Epscu2, Eps2 = 0.002):
# Dim i As Long, j As Long, Pc As Double, Ps As Double
# Dim Dccb As Double    ' Depth concrete compression block
# Dim DNA As Double    ' Depth Neutral Axis
# Dim Epssl As Double    ' steel strain at layer j
# Dim Pnett As Double, Pmax As Double, M0 As Double, XD As Double, NumSects As Long, NumReo As Long
# Dim Pd As Double, Pinc As Double, Md As Double, RowOff As Long, Xeps As Double
# Dim a_ As Double, b_ As Double, NALayer, At, b, dt, k, Mc As Double, Ms As Double, Dcc As Double, Epss As Double
# Dim Fs As Double
    NumSects = Layers.shape[0]
    NumReo = RLayers.shape[0]
    MaxPA = np.zeros((13,1))
    M0 = 0.
    if Code == 3:
        Pmax = Rfcu * Layers[NumSects-1, 5] + RLayers[NumReo-1, 22]
        for i in range(0, NumReo):
            M0 = M0 + RLayers[i, 21] * (Dref - RLayers[i, 3])
    else:
        Pmax = Rfcu * Layers[NumSects-1, 5] + RLayers[NumReo-1, 12]
        for i in range(0, NumReo):
            M0 = M0 + RLayers[i, 11] * (Dref - RLayers[i, 3])
    MaxPA[0, 0] = Pmax
    MaxPA[1, 0] = M0

    # if gaxin > Pmax: return 0, MaxPA

    XD = Layers[NumSects-1, 0] / G

    Pd = Rfcu * Layers[NumSects-1, 5]
    Md = 0.

    for i in range(0, NumReo):
        if RLayers[i, 3] / XD <= RLayers[i, 7]:
            Pinc = RLayers[i, 11]
        else:
            Pinc = RLayers[i, 1] * ((RLayers[i, 0] * (Epscu * (1 - RLayers[i, 3] / XD) - RLayers[i, 18])) - Rfcu)

        Pd = Pd + Pinc
        Md = Md + Pinc * (Dref - RLayers[i, 3])

    MaxPA[2, 0] = Pd
    MaxPA[3, 0] = Md
    MaxPA[4, 0] = XD

    if Code == 3 and n > 0:
        # Find force and moment for X = d/G
        Xeps = Layers[NumSects-1, 0] * (1 - Eps2 / Epscu)
        Pd = Rfcu * Layers[NumSects-1, 5]
        Md = Pd * ((Layers[NumSects-1, 0] - Layers[NumSects-1, 8]) - Dref)
        MaxPA[5, 0] = Pd
        MaxPA[6, 0] = Md
        for i in range(0, NumReo):
            Pinc = RLayers[i, 1] * ((RLayers[i, 0] * (Eps2 * ((XD - RLayers[i, 3]) / (XD-Xeps)) - RLayers[i, 18])) - Rfcu)
            if Pinc > RLayers[i, 11]: Pinc = RLayers[i, 11]

            Pd = Pd + Pinc
            Md = Md + Pinc * (Dref - RLayers[i, 3])

        MaxPA[7, 0] = Pd
        MaxPA[8, 0] = Md

    # Find force and moment for X = d
    Pd = 0
    Md = 0
    XD = Layers[NumSects-1, 0] * G
    i = 0
    while Layers[i, 0] < XD:
        i = i + 1
        if i >= NumSects: break

    Pc = 0
    Mc = 0
    Ps = 0
    Ms = 0
    NALayer = i
    for i in range(0, NALayer):
        Pc = Pc + Layers[i, 4] * Rfcu
        Layers[i, 12] = Layers[i, 11] * Rfcu
        Mc = Mc + Layers[i, 12]
    i = i+1
    if i >= NumSects: i = NumSects - 1
    B1 = Layers[i, 1]
    k = Layers[i, 3]
    if i == 0:
        DLayer = XD
    else:
        DLayer = XD - Layers[i - 1, 0]

    B2 = Layers[i, 1] + k * DLayer
    Dcc = ((B1 + 2 * B2) / (B1 + B2)) * (DLayer / 3)
    if i > 0: Dcc = Dcc + Layers[i - 1, 0]
    Layers[i, 12] = ((B1 + B2) / 2 * DLayer) * Rfcu * Dcc

    Pc = Pc + ((B1 + B2) / 2 * DLayer) * Rfcu

    Mc = Mc + Layers[i, 12]
    Mc = Pc * Dref - Mc
    MaxPA[9, 0] = Pc
    MaxPA[10, 0] = Mc

    DNA = Layers[NumSects-1, 0]
    for i in range(0, NumReo):
        Epss = Epscu * (1 - RLayers[i, 3] / DNA) - RLayers[i, 18]

        Fs = Epss * RLayers[i, 0]
        fys = RLayers[i, 19]

        if Fs > fys: Fs = fys
        if RLayers[i, 3] < XD: Fs = Fs - Rfcu
        Pinc = Fs * RLayers[i, 1]
        if Pinc < -RLayers[i, 4]: Pinc = -RLayers[i, 4]
        #  LForceA(i + 1, 1) = Pinc
        Ps = Ps + Pinc
        Ms = Ms + Pinc * (Dref - RLayers[i, 3])

    MaxPA[11, 0] = Pc + Ps
    MaxPA[12, 0] = Mc + Ms

    if gaxin >= MaxPA[11, 0]:
        return  NumSects + 1, MaxPA

    for i in range(0, NumSects):
        Pc = Layers[i, 5] * Rfcu
        Dccb = Layers[i, 0]
        DNA = Dccb / G
        Ps = 0
        for j in range(0, NumReo):
            Epssl = Epscu * (1 - RLayers[j, 3] / DNA) - RLayers[j, 18]
            if Epssl < -RLayers[j, 6]: Epssl = -RLayers[j, 6]
            if Epssl > RLayers[j, 6]: Epssl = RLayers[j, 6]
            if RLayers[j, 3] < Dccb: Epssl = Epssl - Rfcu / RLayers[j, 0]
            Ps = Ps + Epssl * RLayers[j, 0] * RLayers[j, 1]
        Pnett = Pc + Ps

        if Pnett > gaxin: break

    return i+1, MaxPA


def Nub(Layers, RLayers, Code, Phic, fys, Epscu, G, Rfcu, gaxin):
# Find Phi with a loading line starting at zero axial load
# Dim Nu0c As Double, Nu0s As Double, Nu0 As Double, phib As Double, Nubt As , Double, NumReo As Long, NumSects As Long
# Dim Ku0b As Double, Ku0t As Double, Db As Double, Nubc As Double, Nubs As Double, Dl As Double
# Dim DNA As Double, Epssl As Double, NubA(1 To 8, 1 To 2) As Double, Nu0t As Double
# Dim Layer As Long, i As Long, j As Long, Rfact As Double, Numloops As Long
# Dim Phi0b As Double, Codeval As Long

    NumSects = Layers.shape[0]
    NumReo = RLayers.shape[0]
    NubA = np.zeros((10, 2))

    Phi0b = 0.
    Puic = 0.
    if type(Code) == np.ndarray:
        Codeval = Code[0]
        if Code[1] is not None: Phi0b = Code[1]
        if Code[2] is not None: Phic = Code[2]
    else:
        Codeval = Code

    if Codeval == 3:
        #For i = 1 To 5
        #NubA(i, 1) = ""
        #NubA(i, 2) = ""
        #Next i
        return NubA, gaxin

    if Codeval < 3:
        if Codeval == 1:
            if Phi0b == 0: Phi0b = 0.85
            if Phic == 0: 
                Phic = 0.6
                if type(Code) == np.ndarray:
                    try:
                        if Code[4] >= 0.25: Phic = 0.65
                    except:
                        pass
        else:
            if Phi0b == 0: Phi0b = 0.8
            if Phic == 0: Phic = 0.6

    elif Codeval == 7:
        if Phi0b == None: Phi0b = 0.9
        if Phic == None: Phic = 0.65

    d = RLayers[0, 3]
    # if Codeval == 2:
    #     Ku0b = 0.6
    # elif Codeval == 7:
    if Codeval == 7:
        Ku0b = 0.6
        Ku0t = 3 / 8
    else:
        # fys = RLayers(1, 20)
        Es = RLayers[0, 0]
        Ku0b = Epscu / (Epscu + fys / Es)

    # Find Nu for Ku = 0.4
    DNA = d * 0.4
    Db = DNA * G

    Layer = 0
    Nu0c = 0
    Nu0s = 0
    while Layers[Layer, 0] < Db and Layer < NumSects-1:
        Layer = Layer + 1
    
    Dl = Db - Layers[Layer, 9]
    if Layer > 0:
        Nu0c = Rfcu * Layers[Layer - 1, 5]

    Nu0c = Nu0c + Rfcu * Dl * (Layers[Layer, 1] + Dl * Layers[Layer, 3] / 2)

    for i in range(0, NumReo):
        Epssl = Epscu * (1 - RLayers[i, 3] / DNA)
        if Epssl < -RLayers[i, 6]: Epssl = -RLayers[i, 6]
        if Epssl > RLayers[i, 6]: Epssl = RLayers[i, 6]
        if RLayers[i, 3] < Db: Epssl = Epssl - Rfcu / RLayers[i, 0]
        RLayers[i, 17] = Epssl * RLayers[i, 0] * RLayers[i, 1]
        Nu0s = Nu0s + RLayers[i, 17]

    Nu0 = Nu0c + Nu0s
    NubA[7, 0] = Nu0c
    NubA[8, 0] = Nu0s
    NubA[9, 0] = Nu0

    if Nu0 >= 0:
        Phi0 = Phi0b
    else:
        Rfact = Nu0c / -Nu0s
        Phi0 = Phi0b * Rfact
        if Phi0 < Phic: Phi0 = Phic

    # Find Nub
    # if Code = 7 also find Nut
    if Codeval == 7: 
        Numloops = 2 
    else: 
        Numloops = 1
    for j in range(0, Numloops):
        if j == 0: 
            DNA = d * Ku0b 
        else: 
            DNA = d * Ku0t
        Db = DNA * G

        Layer = 0
        Nubc = 0
        Nubs = 0
        while Layers[Layer, 0] < Db and Layer < NumSects-1:
            Layer = Layer + 1

        Dl = Db - Layers[Layer, 9]
        if Layer > 0:
            Nubc = Rfcu * Layers[Layer - 1, 5]

        Nubc = Nubc + Rfcu * Dl * (Layers[Layer, 1] + Dl * Layers[Layer, 3] / 2)

        for i in range(0, NumReo):
            Epssl = Epscu * (1 - RLayers[i, 3] / DNA)
            if Epssl < -RLayers[i, 6]: Epssl = -RLayers[i, 6]
            if Epssl > RLayers[i, 6]: Epssl = RLayers[i, 6]
            if RLayers[i, 3] < Db: Epssl = Epssl - Rfcu / RLayers[i, 0]
            Nubs = Nubs + Epssl * RLayers[i, 0] * RLayers[i, 1]
        
        Nubt = Nubc + Nubs
        
        NubA[0, j] = DNA
        NubA[1, j] = Nubt
        NubA[2, j] = Nubc
        NubA[3, j] = Nubs

    if Codeval != 7:
        if gaxin <= 0:
            Nu0t = RLayers[NumReo-1, 5]

            if Phi0 < Phi0b:
                phib = 4 * (Phi0b - Phi0) * gaxin / Nu0t
                if phib > Phi0 ** 2:
                    Phi = Phi0
                else:
                    Phi = (Phi0 + (Phi0 ** 2 + phib) ** 0.5) / 2
                    if Phi > Phi0b: Phi = Phi0b
                    if Phi < Phic: Phi = Phic
            else:
                Phi = Phi0b
        else:
            if Phi0 == Phic:
                Phi = Phic
            else:
                phib = 4 * (Phi0 - Phic) * gaxin / Nubt
                if phib > (Phi0) ** 2:
                    Phi = Phic
                else:
                    Phi = (Phi0 + (Phi0 ** 2 - phib) ** 0.5) / 2
                
                if Phi > Phi0b: Phi = Phi0b
                if Phi < Phic: Phi = Phic
    else:
        Phi = PhiACI(gaxin, NubA[1,1], NubA[1,0], Phi0b, Phic)

    NubA[4, 0] = Phi
    NubA[5, 0] = Phi0
    NubA[6, 0] = Phic
    Phiax = Phi
    gaxin = gaxin / Phiax

    return NubA, gaxin


def CentroidsU(Conc, ReoXYR, Layers, RLayers, Epscu, Rfcu, Rfcumax, Code = 1, Epscuc = 0.0025, MaxY = 0., n = 0., Eps2 = 0.002):

    AstSum = 0
    NumReo = ReoXYR.shape[0]
    NumSects = Conc.shape[0]
    Es = ReoXYR[0,3]
    ReoXYR = py_sortt(ReoXYR, [1])
    PsMaxsum = 0.
    PsMaxcsum = 0.
    MsMaxsum = 0.
    MsMaxcsum = 0.
    fcu = Conc[0, 3]
    Alpha1 = 1.0 - 0.003 * fcu
    if Alpha1 < 0.72: Alpha1 = 0.72
    if Alpha1 > 0.85: Alpha1 = 0.85
    # Find layer and cumulative: area, fys, max force, and moment about top face
    for i in range(0, NumReo):
        if ReoXYR[i, 3] == 0: 
            RLayers[i, 0] = Es 
        else: 
            RLayers[i, 0] = ReoXYR[i, 3]
        Ast = (ReoXYR[i, 2] / 2) ** 2 * np.pi    #* ReoXYR(i, 3)
        SDepth = MaxY - ReoXYR[i, 1]
        AstSum = AstSum + Ast
        fys = ReoXYR[i, 5]

        RLayers[i, 19] = fys
        RLayers[i, 20] = ReoXYR[i, 4]

        PsMax = Ast * fys
        RLayers[i, 4] = PsMax  # steel force at yield
        PsMaxsum = PsMaxsum + PsMax

        if ReoXYR[i, 4] != 0: RLayers[i, 18] = ReoXYR[i, 4] / (RLayers[i, 0] * Ast)
        if abs(Es * (Epscuc - RLayers[i, 18])) < fys:
            PsMaxc = Ast * Es * (Epscuc - RLayers[i, 18])
        elif (Epscuc - RLayers[i, 18]) > 0:
            PsMaxc = fys * Ast
        else:
            PsMaxc = -fys * Ast

        if Code < 3:
            PsMaxc = PsMaxc - Ast * fcu * Alpha1
        else:
            PsMaxc = PsMaxc - Ast * Rfcumax
        
        PsMaxcsum = PsMaxcsum + PsMaxc

        MsMax = PsMax * SDepth
        MsMaxsum = MsMaxsum + MsMax
        MsMaxc = PsMaxc * SDepth
        MsMaxcsum = MsMaxcsum + MsMaxc

        RLayers[i, 1] = Ast
        RLayers[i, 2] = AstSum
        RLayers[i, 3] = SDepth

        RLayers[i, 5] = PsMaxsum
        RLayers[i, 6] = fys / Es

        if RLayers[i, 6] + RLayers[i, 18] > Epscu:
            RLayers[i, 7] = 0
        else:
            RLayers[i, 7] = 1 - (RLayers[i, 6] + RLayers[i, 18]) / Epscu    # Min depth ratio for elastic steel strain
        
        RLayers[i, 8] = 1 + (RLayers[i, 6] - RLayers[i, 18]) / Epscu    # Max depth ratio for elastic steel strain
        RLayers[i, 9] = Ast * Es * (Epscu - RLayers[i, 18])    # C factor for steel in elastic range
        RLayers[i, 10] = Ast * Es * Epscu * SDepth    # D factor for steel in elastic range
        RLayers[i, 11] = PsMaxc
        RLayers[i, 12] = PsMaxcsum
        RLayers[i, 13] = MsMax
        RLayers[i, 14] = MsMaxsum
        RLayers[i, 15] = MsMaxc
        RLayers[i, 16] = MsMaxcsum

        # for Code = EC2 adjust maximum compression force and moment for reduced compression strain

        if Code == 3:
            if Eps2 < RLayers[i, 6]:
                RLayers[i, 21] = Eps2 / RLayers[i, 6] * RLayers[i, 4] - Ast * Rfcumax
            else:
                RLayers[i, 21] = RLayers[i, 4] - Ast * Rfcumax
            if i == 0:
                RLayers[i, 22] = RLayers[i, 21]
            else:
                RLayers[i, 22] = RLayers[i - 1, 22] + RLayers[i, 21]
    
    j = 0

    if PsMaxsum > 0: DCentStt = MsMaxsum / PsMaxsum
    if PsMaxcsum > 0: Dcentstc = MsMaxcsum / PsMaxcsum

    # Find area and centroid of concrete layers

    DConct = 0
    AConcsum = 0
    MAConcsum = 0

    for i in range(0, NumSects):
        DLayer = Conc[i, 0]
        if i > 0: DConct = Layers[i - 1, 0]
        DConcb = DConct + DLayer
        Layers[i, 0] = DConcb

        B1 = Conc[i, 1]    # - Conc(i, 4)
        B2 = Conc[i, 2]    # - Conc(i, 5)

        MRConc = 1
        #if Conc(i, 6) > 0: MRConc = Conc(i, 6) / Conc(1, 6)

        if MRConc != 1:
            B1 = B1 * MRConc
            B2 = B2 * MRConc
        k = (B2 - B1) / DLayer
        Layers[i, 1] = B1
        Layers[i, 2] = B2
        Layers[i, 3] = k
        Layers[i, 4] = (B1 + B2) / 2 * DLayer    # layer area
        AConcsum = AConcsum + Layers[i, 4]
        Layers[i, 5] = AConcsum
        Layers[i, 6] = ((2 * B1 + B2) / (B1 + B2)) * DLayer / 3    # height of centroid from bottom of layer
        if i == 0:
            MAConcsum = Layers[i, 4] * (DConct + Layers[i, 6])
        else:
            MAConcsum = Layers[i - 1, 5] * (Layers[i - 1, 8] + DLayer) + Layers[i, 4] * Layers[i, 6]
    
        Layers[i, 7] = MAConcsum
        Layers[i, 8] = MAConcsum / AConcsum  # Height of combined concrete centroid about base
        if i == 0:
            Layers[i, 9] = 0
        else:
            Layers[i, 9] = Layers[i - 1, 0]

        Layers[i, 10] = Layers[i, 0] - Layers[i, 6]
        Layers[i, 11] = Layers[i, 10] * Layers[i, 4]

        # Find layer and total concrete I about base of each layer
        LastReoLayer = 0

    Dref = Layers[-1, 0] - Layers[-1, 8]

    # First moment of area and centroid, full section in compression
    # Total compressive force

    if Code < 3:
        Pc = Layers[-1, 5] * fcu * Alpha1
    else:
        Pc = Layers[-1, 5] * Rfcumax
    if Code == 3:  # and n > 0: 
        Pcomp = Pc + RLayers[-1, 22] 
    else: 
        Pcomp = Pc + RLayers[-1, 12]
    # Total moment about top face
    Mcomp = 0

    if Code == 3:
        for i in range(0, NumReo):
            Mcomp = Mcomp + RLayers[i, 21] * (RLayers[i, 3])
        Mcomp = Mcomp + Pc * (Layers[-1, 0] - Layers[-1, 8])
    else:
        Mcomp = Pc * (Layers[-1, 0] - Layers[-1, 8]) + RLayers[-1, 16]

    DrefComp = Mcomp / Pcomp
    Mcompc = Pcomp * (Dref - DrefComp)
    return Pcomp, Mcomp, Mcompc, Dref, DrefComp  #, RLayers 


@xl_func
@xl_arg('b', 'numpy_array')
def test1(a, b, c):
    a2, b2 = test2(a, b)
    if c == 1:
        return [a,a2]
    elif c == 2:
        return b
    else:
        return b2

def test2(a, b):
    a = a*2
    b[0]  = b[0]*10
    return a, b


def FindNAU(Layers, RLayers, NALayer, LForceA, G, Rfcu, gaxin, Dref, DrefComp, Epscu, Code, MaxPA, n = 0.):
# Dim k As Double, b As Double, dt As Double, E As Double
# Dim At As Double, NAA, XArows As Long
# Dim a_ As Double, b_ As Double, c_ As Double, d_ As Double, Cinc As Double
# Dim XA(), x As Double


# Dim Xmin As Double, XMax As Double, Pdiff As Double, Pdiffp As Double, NumReo As Long, NumSects As Long
# Dim Dcc As Double, Xp As Double, Xpp As Double, Dccomp As Double, Epss As Double, Fs As Double
# Dim MinER As Double, MaxER, Ds As Double, IFact As Double, IDiffP As Double, IDiffM As Double
# Dim Pc As Double, Ps As Double, Mc As Double, Ms As Double, Pinc As Double
# Dim i As Long, m As Long, n As Long
    MinAx = 1.
    NumReo = RLayers.shape[0]
    NumSects = Layers.shape[0]
    # if NumReo > 8: 
    #     XArows = NumReo + 12 
    # else: 
    XArows = 23
    XmomA = np.zeros(XArows)
    
    if Code == 3 and n > 0: 
        # if gaxin > MaxPA[0, 0]:
        #     return MaxPA #"NA outside concrete section not yet supported for EC 2"

        # else: # gaxin < MaxPA[7, 0]:
        IDiffP = MaxPA[7, 0] - MaxPA[11, 0]
        IDiffM = MaxPA[8, 0] - MaxPA[12, 0]
        IFact = (gaxin - MaxPA[11, 0]) / IDiffP
        XmomA[6] = MaxPA[9, 0] + (MaxPA[5, 0] - MaxPA[9, 0]) * IFact
        XmomA[7] = MaxPA[10, 0] + (MaxPA[6, 0] - MaxPA[10, 0]) * IFact
        XmomA[10] = MaxPA[11, 0] + IDiffP * IFact
        XmomA[11] = MaxPA[12, 0] + IDiffM * IFact
        XmomA[8] = XmomA[10] - XmomA[6]
        XmomA[9] = XmomA[11] - XmomA[7]
        # else:
        #     # IDiffP = MaxPA[7, 0] - MaxPA[11, 0]
        #     # IDiffM = MaxPA[8, 0] - MaxPA[12, 0]
        #     IDiffP = Pcomp - MaxPA[7, 0]
        #     IDiffM = Mcompc - MaxPA[8, 0]
        #     IFact = (gaxin - MaxPA[7, 0]) / IDiffP

        #     XmomA[6] = MaxPA[5, 0]
        #     XmomA[7] = MaxPA[6, 0]
        #     XmomA[10] = MaxPA[7, 0] + IDiffP * IFact
        #     XmomA[11] = MaxPA[8, 0] + IDiffM * IFact
        #     XmomA[8] = XmomA[10] - XmomA[6]
        #     XmomA[9] = XmomA[11] - XmomA[7]
        
        return XmomA

    # Find depth of NA for NA within the concrete section
    if NALayer <= Layers.shape[0]:
        k = Layers[NALayer-1, 3]
        b = Layers[NALayer-1, 1]
        #E = E_2
        if NALayer > 1:
            dt = Layers[NALayer - 2, 0]
            At = Layers[NALayer - 2, 5]
        else:
            dt = 0
            At = 0

        if NALayer > 1: 
            Xmin = Layers[NALayer - 2, 0] / G 
        else: 
            Xmin = XTol
        XMax = Layers[NALayer-1, 0] / G
        Xp = Xmin    # (Xmin + XMax) / 100

        n = 0
        while n <= 20:
            a_ = 0
            b_ = 0
            c_ = 0
            d_ = 0
            for m in range(0, NumReo):

                MinER = RLayers[m, 7]
                MaxER = RLayers[m, 8]
                Ds = RLayers[m, 3]
                if Ds / Xp <= MinER:
                    c_ = c_ + RLayers[m, 11]

                elif Ds / (Xp * G) <= 1:
                    c_ = c_ + RLayers[m, 9] - RLayers[m, 1] * Rfcu
                    d_ = d_ - RLayers[m, 10]
                elif Ds / Xp < MaxER:
                    c_ = c_ + RLayers[m, 9]
                    d_ = d_ - RLayers[m, 10]
                else:
                    c_ = c_ - RLayers[m, 4]

            a_ = Rfcu * k * G ** 2 / 2
            b_ = Rfcu * G * (b - k * dt)
            if NALayer > 1: c_ = c_ + Rfcu * (At - b * dt + k * dt ** 2 / 2)

            c_ = c_ - gaxin
        # return np.array([a_, b_,c_,d_])
            if abs(a_) < 0.001:
                coeff = np.array([d_, c_, b_])
            else:
                coeff = np.array([d_, c_, b_, a_])
            NAA = poly.polyroots(coeff)
            nroots = NAA.shape[0]

            for i in range(0, nroots):
                if NAA[i] >= Xmin * 0.8 :   
                    x = NAA[i]
                    break

            Pdiff = CheckForce(a_, b_, RLayers, x, NALayer, At, b, dt, k, NumReo, G, Rfcu) - gaxin
            if abs(Pdiff) <= MinAx: break
            if Pdiff < 0:
                if x > Xmin: Xmin = x
            else:
                if x < XMax: XMax = x
        
            Pdiffp = CheckForce(a_, b_, RLayers, Xp, NALayer, At, b, dt, k, NumReo, G, Rfcu) - gaxin
            if Pdiffp < 0:
                if Xp > Xmin: Xmin = Xp
            else:
                if Xp < XMax: XMax = Xp

            Xpp = Xp
            Xp = (XMax + Xmin) / 2
            if Xp == Xpp:
                if Pdiff > 0: 
                    Xp = (Xpp + Xmin) / 2 
                else: 
                    Xp = (Xpp + XMax) / 2
            n = n + 1
        
        Dccomp = x * G

        XmomA[0] = x
        XmomA[1] = Dccomp
        XmomA[2] = NALayer
        XmomA[3] = Pdiff
        XmomA[4] = Dref
        XmomA[5] = DrefComp
        XmomA[12] = a_
        XmomA[13] = b_
        XmomA[14] = c_
        XmomA[15] = d_
        XmomA[16] = gaxin
        # return Layers
        # Find layer forces and moments
        Pc = 0
        Mc = 0
        Ps = 0
        Ms = 0
        i = 0
        if NALayer > 1:
            for i in range(0, NALayer - 1):
                Pc = Pc + Layers[i, 4] * Rfcu
                Layers[i, 12] = Layers[i, 11] * Rfcu
                Mc = Mc + Layers[i, 12]
            i = i+1
        B1 = Layers[i, 1]
        k = Layers[i, 3]
        if i == 0:
            DLayer = Dccomp
        else:
            DLayer = Dccomp - Layers[i - 1, 0]

        B2 = Layers[i, 1] + k * DLayer
        Dcc = ((B1 + 2 * B2) / (B1 + B2)) * (DLayer / 3)
        if i > 0: Dcc = Dcc + Layers[i - 1, 0]
        Layers[i, 12] = ((B1 + B2) / 2 * DLayer) * Rfcu * Dcc

        Pc = Pc + ((B1 + B2) / 2 * DLayer) * Rfcu

        Mc = Mc + Layers[i, 12]
        Mc = Pc * Dref - Mc
        XmomA[6] = Pc
        XmomA[7] = Mc


        for i in range(0, NumReo):
            Epss = Epscu * (1 - RLayers[i, 3] / x) - RLayers[i, 18]

            Fs = Epss * RLayers[i, 0]
            fys = RLayers[i, 19]

            if Fs > fys: Fs = fys
            if RLayers[i, 3] < Dccomp: Fs = Fs - Rfcu
            Pinc = Fs * RLayers[i, 1]
            if Pinc < -RLayers[i, 4]: Pinc = -RLayers[i, 4]
            LForceA[i + 1, 0] = Pinc
            Ps = Ps + Pinc
            Ms = Ms + Pinc * (Dref - RLayers[i, 3])

        LForceA[0, 0] = Ps
        XmomA[8] = Ps
        XmomA[9] = Ms

        XmomA[10] = (Pc + Ps)
        XmomA[11] = (Mc + Ms)

    return XmomA

@xl_func()
@xl_arg('RLayers', 'numpy_array')
@xl_arg('NALayer', 'int')
@xl_arg('NumReo', 'int')
def CheckForce(a_, b_, RLayers, x, NALayer, At, b, dt, k, NumReo, G, Rfcu):

    c_ = 0.
    d_ = 0.
    for m in range(0, NumReo):
        MinER = RLayers[m, 7]
        MaxER = RLayers[m, 8]
        Ds = RLayers[m, 3]
        if Ds / x <= MinER:
            Cinc = RLayers[m, 11]

        elif Ds / x <= 1: # (x * G) <= 1:
            Cinc = RLayers[m, 9] - RLayers[m, 1] * Rfcu
            d_ = d_ - RLayers[m, 10]
        elif Ds / x < MaxER:
            Cinc = RLayers[m, 9]
            d_ = d_ - RLayers[m, 10]
        else:
            Cinc = -RLayers[m, 4]

        c_ = c_ + Cinc

    # XmomA(m + 8, 1) = Cinc

    if NALayer > 1: c_ = c_ + Rfcu * (At - b * dt + k * dt ** 2 / 2)

    return a_ * x ** 2 + b_ * x + c_ + d_ / x


@xl_func()
@xl_arg('ConcAR', 'numpy_array')
@xl_arg('ReoXYR', 'numpy_array')
@xl_arg('xNA', 'float')
@xl_arg('XRef', 'float')
@xl_arg('Rfcu', 'float')
@xl_arg('n', 'float')
@xl_arg('Eps2', 'float')
@xl_arg('Epscu2', 'float')
@xl_arg('Epscuc', 'float')
def CheckForceP(xNA, ConcAR, ReoXYR, DRef, XRef, Rfcu, n, Eps2, Epscu2, Epscuc, MomFact = 0., Out = 1, gaxin = 0.):
# Find axial force for a parabolic-rectangular stress block
### XRef added - update function calls
    i = 0
    if Out == 1:
        i = 0
    axforce = 0.
    MomNA = 0.
    McY = 0.
    nrows = ConcAR.shape[0]
    D = ConcAR[nrows-1,0] + ConcAR[nrows-1,8]
    hrmax = D * (Epscu2-Eps2)/Epscu2
    if xNA >= D:
        hr = hrmax
        hp = xNA - hr
        Epscu2m = Eps2 * xNA/hp
    else: 
        hp = xNA * Eps2/Epscu2
        hr = xNA - hp
        Epscu2m = Epscu2
    Func = "ParabFM"
    fun = globals()[Func]
    
    LayerForce = np.zeros((nrows, 14))
    LayerForce[0, 13] = xNA
    # Concrete Forces
    x2 = 0.
    while x2 < hr:
        # Rectangular part
        x1 = x2
        x2 = x2 + ConcAR[i, 0]
        w_1 = ConcAR[i, 1]
        if x2 > hr: x2 = hr
        k = ConcAR[i, 6]
        k2 = ConcAR[i, 7]
        if MomFact == 0:
            Force = (x2-x1) * (w_1 + k*(x2-x1)/2) * Rfcu
        else:
            Force1 = (x2-x1) * w_1 * Rfcu
            Force2 = (x2-x1) * (k*(x2-x1)/2) * Rfcu
            Force = Force1 + Force2
            Mom = Force1*(x2-x1)/2 + Force2*(x2-x1)*2/3 
            if Mom != 0:
                DCent = Mom/Force
                CentX = DRef - (x1 + DCent)
                LayerForce[i, 9] = Force * CentX
                MomNA = MomNA + LayerForce[i, 9]
                CentY = (ConcAR[i, 4] + k2 * DCent) - XRef
                LayerForce[i, 11] = Force * CentY
                McY = McY + LayerForce[i, 11]
        axforce = axforce + Force
        LayerForce[i, 0] = Force
        LayerForce[i, 3] = x1
        LayerForce[i, 4] = x2
        i = i+1
        if i >= nrows: break
    if i > 0: 
        i = i-1
        x2 = ConcAR[i, 8]
    while x2 < xNA:
        # Parabolic part
        if i == 0:
            x1 = 0
        else:
            x1 = LayerForce[i-1, 6]
        if (ConcAR[i, 8]+ConcAR[i, 0]) > xNA:
            x2 = hp
        else:
            x2 = (ConcAR[i, 8]+ConcAR[i, 0]) - hr
        # else:
        #     x2 = hp
        # if x2 > hp:  
        #     x2 = hp # Layers[i, 0] - xNA
        # elif x2 + hr > (ConcAR[i, 8]+ConcAR[i, 0]): 
        #     x2 = (ConcAR[i, 8]+ConcAR[i, 0]) - hr
        LayerForce[i, 5] = x1
        LayerForce[i, 6] = x2
        if x2 > 0:
            k = ConcAR[i, 6]
            k2 = ConcAR[i, 7]
            w_1 = ConcAR[i, 1] + k*(hr+x1-ConcAR[i, 8])
            #if x1 > 0: w_1 = w_1 + k*x1
            LayerForce[i, 7] = w_1
            LayerForce[i, 8] = k
            Parama = [hp, w_1, x1, k, Rfcu, n, 0]
            Force = quad(fun, x1, x2, Parama)
            axforce = axforce + Force[0]
            LayerForce[i, 1] = Force[0]
            Parama[6] = 1
            Mom = quad(fun, x1, x2, Parama)
            if Mom[0] != 0:
                DCent = Mom[0]/Force[0]
                #return [Mom[0], Force[0], DCent, x1, x2]
                CentX = DRef - (hr + DCent) #(ConcAR[i, 8] + LayerForce[i,4] + DCent)
                LayerForce[i, 10] = Force[0] * CentX
                MomNA = MomNA + LayerForce[i, 10]
                CentY = (ConcAR[i, 4] + k2*(hr + DCent-ConcAR[i, 8])) - XRef
                LayerForce[i, 12] = Force[0] * CentY
                McY = McY + LayerForce[i, 12]
        i = i+1
        if i >= nrows: break
        x2 = ConcAR[i, 8]
    LayerForce[:, 2] = LayerForce[:, 0] + LayerForce[:, 1]
    
    # Steel forces
    NumReo = ReoXYR.shape[0]
    Ps = 0.
    Ms = 0.
    MsY = 0.
    xmax = ConcAR[0,9] #ConcAR[-1,0] + ConcAR[-1,8]
    for i in range(0, NumReo):
        xbar = xmax-ReoXYR[i, 1]
        Epss = Epscu2m * (1 - xbar / xNA) - ReoXYR[i, 4]
        ReoXYR[i, 8] = Epss
        Fs = Epss * ReoXYR[i, 3]
        fys = ReoXYR[i, 5]

        if abs(Fs) > fys: Fs = fys * np.sign(Fs)
        if Fs > 0:
            if xbar < hr:
                Fs = Fs - Rfcu
            else:
                if n > 0: Fs = Fs - Rfcu * (1 - ((xbar-hr)/hp)**n) 
        Pinc = Fs * ReoXYR[i, 6]
        # if Pinc < -ReoXYR[i, 5]: Pinc = -ReoXYR[i, 5]
        ReoXYR[i, 7] = Pinc
        #  LForceA(i + 1, 1) = Pinc
        Ps = Ps + Pinc
        Ms = Ms + Pinc * (DRef - xbar)
        MsY = MsY + Pinc * (ReoXYR[i, 0] - XRef)

    axforce = axforce + Ps
    MomNA = MomNA + Ms
    MomY = McY + MsY
    if Out == 1:
        return [axforce, MomNA, xNA, MomY]
    elif Out == 2:
        return [axforce-Ps, Ps, axforce, MomNA-Ms, Ms, MomNA, xNA, McY, MsY, MomY]
    elif Out == 3:
        return axforce - gaxin
    elif Out == 4:
        return ReoXYR
    else:
        return LayerForce


@xl_func()
@xl_arg('Parama','numpy_array', ndim=1)
def ParabFM(x, Parama):
    h, w_1, x1, k, Rfcu, n, Momfact = Parama
    Force = (1-((x/h)**n))*(w_1+k*(x-x1))*Rfcu
    if Momfact > 0: mom = Force * x
    if Momfact == 0:
        return Force
    else: 
        return mom



def Trim2SB(TrapList, SBDepth):
# Dim NumRows As Long, Baseoff As Long, TopY As Double, TrapOut(), Maxsegs As Long, i As Long, j As Long, KW As Double, k As Long

    NumRows = TrapList.shape[0]

    Maxsegs = 6
    TopY = TrapList[-1, 0]
    for i in range(NumRows - 2, -1, -2):
        if TrapList[i, 1] > Maxsegs: Maxsegs = TrapList[i, 1]
        if TopY - TrapList[i, 0] > SBDepth: 
            break

    if i < 0:
        return TrapList

    Baseoff = i
    k = NumRows - Baseoff - 1
    TrapOut = np.zeros((NumRows - Baseoff , Maxsegs + 2))
    if Baseoff+3 < NumRows:
        for i in range(NumRows - 2, Baseoff + 1, -2):
            TrapOut[k, 0] = TrapList[i + 1, 0]
            TrapOut[k, 1] = TrapList[i + 1, 1]
            TrapOut[k-1, 0] = TrapList[i, 0]
            TrapOut[k-1, 1] = TrapList[i, 1]
            for j in range(2, int(TrapList[i, 1]) + 3):
                TrapOut[k, j] = TrapList[i + 1, j]
                TrapOut[k-1, j] = TrapList[i, j]
            k = k - 2
        i = i-2
    
    TrapOut[1, 0] = TrapList[i + 1, 0]
    TrapOut[1, 1] = TrapList[i + 1, 1]

    for j in range(2, int(TrapList[i, 1]) + 3):
        TrapOut[1, j] = TrapList[i + 1, j]
        TrapOut[0, j] = TrapList[i, j]

    TrapOut[0, 1] = TrapList[i, 1]
    TrapOut[0, 0] = TopY - SBDepth
    KW = (TrapList[i + 1, 0] - TrapOut[0, 0]) / (TrapList[i + 1, 0] - TrapList[i, 0])
    for j in range(2, int(TrapList[i, 1]) + 3):
        TrapOut[0, j] = TrapList[i + 1, j] + (TrapList[i, j] - TrapList[i + 1, j]) * KW
    
    return TrapOut


def RnfActXY(RCoord, XCent, Ycent, YTop, Epsc, DNA, DSB, fc, G):
# Dim NumRows As Long, Epss As Double, Es As Double, i As Long, Sigs As Double, Sigy As Double, Area As Double
# Dim Force As Double, Dr As Double
    OutA = np.zeros((2, 3))
    
    NumRows = RCoord.shape[0]
    Es = RCoord[0, 3]
    Sigy = RCoord[0, 5]
    for i in range(0, NumRows):
        if RCoord[i, 7] != 0:
            Force = RCoord[i, 7]
        else:
            Dr = YTop - RCoord[i, 1]
            Epss = Epsc * (1 - Dr / DNA)
            Area =  np.pi * RCoord[i, 2]  ** 2 / 4
            if RCoord[i, 3] != 0: Es = RCoord[i, 3]
            if RCoord[i, 4] != 0: Epss = Epss - RCoord[i, 4] / (Area * Es)
            if RCoord[i, 5] != 0: Sigy = RCoord[i, 5]
            Sigs = Epss * Es
            if Sigs > Sigy: Sigs = Sigy
            if Sigs < -Sigy: Sigs = -Sigy
            if Dr < DNA * G: Sigs = Sigs - fc
            Force = Sigs * Area
        OutA[0, 0] = OutA[0, 0] + Force
        OutA[0, 1] = OutA[0, 1] + Force * RCoord[i, 1]
        OutA[1, 1] = OutA[1, 1] + Force * RCoord[i, 0]

    OutA[0, 2] = OutA[0, 1] / OutA[0, 0] - Ycent   # Eccentricty MX from concrete centroid
    OutA[1, 2] = OutA[1, 1] / OutA[0, 0] - XCent   # Eccentricty MY from concrete centroid
    OutA[0, 1] = OutA[0, 0] * OutA[0, 2]     # MX about centroid
    OutA[1, 1] = OutA[0, 0] * OutA[1, 2]     # MY about centroid

    return OutA


def XGTD(XmomA, Layers, MaxPA, gaxin, Rfcumax):
# Dim XmomA(0 To 19, 1 To 1), Pmax As Double, NumSects As Long
# Dim M0 As Double, XD As Double, Pd As Double, Md As Double
# Dim Mu As Double
    NumSects = Layers.shape[0]
    Pmax = MaxPA[0, 0]  # Max axial force
    M0 = MaxPA[1, 0]    # Moment under max axial force
    if gaxin > Pmax: return 'Applied load > Pmax'

    XD = Layers[-1, 0]  #MaxPA[4, 0]    # Overall depth of section
    XmomA[0] = XD
    XmomA[1] = Layers[-1, 0]    # Depth bottom of section

    Pd = XmomA[22]    # Concrete force for X = Xd
    Mdx = MaxPA[12, 0]  # XmomA[18]    # Concrete momentX for X = Xd
    Mdy = XmomA[21]    # Concrete momentY for X = Xd

    XmomA[13] = Pd
    XmomA[14] = Mdx

    Mfact = (gaxin - Pd) / (Pmax - Pd)
    Mux = Mdx + (M0 - Mdx) * Mfact
    Muy = Mdy + (M0 - Mdy) * Mfact
    XmomA[15] = gaxin - XmomA[13]
    XmomA[16] = Mux - XmomA[14]

    XmomA[2] = NumSects + 1
    XmomA[3] = 0
    XmomA[6] = (Rfcumax * Layers[-1, 5])
    XmomA[7] = 0
    XmomA[8] = gaxin - XmomA[6]
    XmomA[10] = gaxin
    XmomA[11] = Mux
    XmomA[12] = Muy
    return XmomA

@xl_func
@xl_arg('UnitsA', 'numpy_array<var>')
@xl_arg('ConcA', 'numpy_array')
@xl_arg('Reo', 'numpy_array')
@xl_arg('Loads', 'numpy_array')
@xl_return('numpy_array')
def py_ConvertConcUnits(UnitsA, ConcA, Reo, Loads, Out = 0):
    ResUnitA = np.empty((4, 2), dtype=object)
    # StressUnitA = np.empty((1, 2), dtype=object)
    # MomUnitA = np.empty((1, 2), dtype=object)
    # LunitA = np.empty((1, 2), dtype=object)
    ResUnitA[:,0] = 1. 
    ResUnitA[:,1] = UnitsA[:, 0]
    FactA = ConvertUnitsC(ResUnitA, ConcA, Reo, Loads) 
    return FactA


def ConvertUnitsC(UnitsA, ConcA, Reo, Loads):  #ForceUnitA, StressUnitA, MomUnitA, LunitA, 
# Dim Momfact As Double, Forcefact As Double, LFact As Double, StressFact As Double
# Dim i As Long, j As Long

    # ForceUnitA[0,0] = 1.
    # StressUnitA[0,0] = 1.
    # MomUnitA[0,0] = 1.
    # LunitA[0,0] = 1.
    # if type(UnitsA[0,0]) == np.float64:
    if UnitsA[0,1] == 0:
        UnitsA[0,1] = "kN"
        UnitsA[1,1] = "MPa"
        UnitsA[2,1] = "kN.m"
        UnitsA[3,1] = "mm"
    elif UnitsA[0, 1] == 1.:
        UnitsA[:, 1] = ""
        UnitsA[:, 0] = 1.
            # ForceUnitA[0,1] = ""
            # StressUnitA[0,1] = ""
            # MomUnitA[0,1] = ""
            # LunitA[0,1] = ""
    # else:
    #     ForceUnitA[0,1] = UnitsA[0, 0]
    #     StressUnitA[0,1] = UnitsA[1, 0]
    #     MomUnitA[0,1] = UnitsA[2, 0]
    #     LunitA[0,1] = UnitsA[3, 0]
    if UnitsA[0, 1] != "":
        UnitFacts = py_ToSIBase(UnitsA)
        try:
            # UnitFacts[0,0] = UnitFacts[0,0] / 1000.
            UnitFacts[1,0] = UnitFacts[1,0] / 1000000. 
            UnitFacts[2,0] = UnitFacts[2,0] * 1000. 
            UnitFacts[3,0] = UnitFacts[3,0] * 1000.  
        except:
            pass
    #if UnitsA[0, 1] != 1:
        Forcefact = UnitFacts[0,0] #1000.
        StressFact = UnitFacts[1,0] #1.
        MomFact = UnitFacts[2,0] #1000000.
        LFact = UnitFacts[3,0] #1.
        if LFact != 1:        
            ConcA[:, 0:2] = ConcA[:, 0:2] * LFact
            Reo[:, 0:4] = Reo[:, 0:4] * LFact
            Reo[:, 5] = Reo[:, 5] * LFact

        if StressFact != 1:
            ConcA[:, 2] = ConcA[:, 2] * StressFact
            Reo[:, 6] = Reo[:, 6] * StressFact
            Reo[:, 8] = Reo[:, 8] * StressFact
        
        if Forcefact != 1:
            Reo[:, 7] *= Forcefact
            Loads[0, 0] *= Forcefact
        
        if MomFact != 1:
            Loads[0, 1] = Loads[0, 1] * MomFact
            Loads[0, 2] = Loads[0, 2] * MomFact
    
    else:
        Momfact = 1.
        Forcefact = 1.
        LFact = 1.
        StressFact = 1.
        UnitFacts = np.zeros((4,2))
        UnitFacts[:, 0] = 1.

    return (UnitFacts[:, 0]) #np.array([Momfact, Forcefact, LFact, StressFact])


@xl_func
@xl_arg('EStressin', 'numpy_column<var>')
@xl_arg('Axin', 'numpy_column')
@xl_arg('Momin', 'numpy_column')
@xl_arg('Out1', 'int')
@xl_arg('Out2', 'int')
@xl_arg('SectionA', 'numpy_array', ndim = 2)
@xl_arg('CodeA', 'numpy_row')
@xl_arg('Prestress', 'numpy_column<var>')
@xl_return('numpy_array<var>', ndim = 1)
# @xl_return('var[][]')
def py_EStress(EStressin, Axin, Momin, Out1, Out2, Prestress = [], CodeA= [], SectionA = [], Ect = 0., CrackedA = [], Betat = 0., Mcr_Ec2 = 0.):
    W = EStressin[0]
    if type(SectionA) != np.ndarray: Depth = EStressin[1]
    DiaBot = EStressin[5]
    NumBot = EStressin[6]
    CovBot = EStressin[7]
    DiaTop = EStressin[2]
    NumTop = EStressin[3]
    CovTop = EStressin[4]
    Fc = EStressin[8]
    Fys = EStressin[9]
    Es = EStressin[10]
    if Ect == 0: 
        Ec = EStressin[11] 
    else: 
        Ec = Ect
    Fct = EStressin[12]
    Epscs = EStressin[13]
                                            
    Dtop = CovTop + DiaTop / 2
    DBot = Depth - (CovBot + DiaBot / 2)
    Ig = Depth ** 3 * W / (12 * 1000000000000)
                                        
    Asbot = NumBot * (DiaBot / 2) ** 2 * np.pi
    Astop = NumTop * (DiaTop / 2) ** 2 * np.pi
    Eys = Fys / Es

    if type(CodeA) == np.ndarray:
        code = CodeA[0]
        CodeVer = CodeA[1] if len(CodeA) > 1 else 1
        if CodeVer < 1: CodeVer = 1
    else:
        code = 1
        CodeVer = 1
                                        
    MR = Es / Ec
    NMR = Es / Ec - 1
    SRF = 1 - Ec / Es
                                            
        
    if code == 3 or code == 6:
        if Betat == 0:
            if EStressin.shape[0] > 14: 
                Beta = EStressin[14] 
            else: Beta = 0.5
        else:
            Beta = Betat
        
        if EStressin.shape[0] > 15: 
            k_t = EStressin[15] 
        else: 
            k_t = 0.4
    elif code == 4 or code == 5:
        if EStressin.shape[0] > 14: 
            Mq_Md = EStressin[14] 
        else: 
            Mq_Md = 1.                                            
                                        
    EStressA = np.zeros((Axin.shape[0], 14), dtype = object)


    Igc = Ig * 1000000000000
                                        
    if type(Prestress) == np.ndarray: PStress1 = Prestress[1]
                                        
    NumAx = Axin.shape[0]
    for i in range(0, NumAx):
        Ax = Axin[i]
        if type(SectionA) == np.ndarray:
            if SectionA[i, 0] > 0:
                Depth = SectionA[i, 0]
                DBot = Depth - (CovBot + DiaBot / 2)
                Ig = Depth ** 3 * W / (12 * 1000000000000)
            
            if SectionA.shape[1] > 1:
                if SectionA[i, 1] > 0: Astop = SectionA[i, 1]

            if SectionA.shape[1] > 1:
                if SectionA[i, 2] > 0: Asbot = SectionA[i, 2]

        Mome = Momin[i]
                                                            
        X = 0
        Sigctens = 0
                                        
        # Calculate Prestress force and prestress moment
        PSMoment = 0
        PSTotal = 0
        Epsstop = 0. 
        Epssbot = 0. 
        if type(Prestress) == np.ndarray:
                                        
            if Prestress[0] != 0:
                Epsstop = Prestress[0] / Es
                PSForce = Prestress[0] * Astop / 1000
                PSMoment = PSForce * (Depth / 2 - Dtop) / 1000   # Moment about conc centroid
                PSTotal = PSForce
            
            if Prestress[1] != 0:
                Epssbot = Prestress[1] / Es
                PSForce = Prestress[1] * Asbot / 1000
                PSMoment = PSMoment + PSForce * (Depth / 2 - DBot) / 1000     # Moment about conc centroid
                PSTotal = PSTotal + PSForce
        
        # Calculate nett moment, axial force and eccentricity
        NettMom = (Mome + PSMoment)
        if abs(NettMom) == 0: NettMom = 0.000001
        NettAx = round(Ax + PSTotal, 6)
                                        
        # Check for zero load
        if NettMom == 0 and NettAx == 0:
            SigC = 0
            strc = 0
            Strscomp = 0
            Strstens = 0
            Strctens = 0
            #GoTo ZeroLoad  
                                    
#         #   Max compressive and tensile force and moment
        Maxcomp, Maxcompmom, MaxTens, Maxtensmom, EComp, ETens, mSign, DComp, DTens, AsComp, AsTens, CovTens, NumTens, Diatens, E_1, E_2, NettMom = EStressMaxAx(W, Depth, Fc, Asbot, Astop, NMR, Dtop, DBot, NettAx, NettMom, Fys, CovBot, NumBot, DiaBot, CovTop, NumTop, DiaTop)
      # Maxcomp, Maxcompmom, MaxTens, Maxtensmom, EComp, ETens, mSign, DComp, DTens, AsComp, AsTens, CovTens, NumTens, Diatens, E_1, E_2                                      
                                    
    # Depth of NA for 0 axial load
        A = W / 2
        b = AsComp * NMR + AsTens * MR
        c = -(AsComp * NMR * DComp + AsTens * MR * DTens)
        coeff = np.array([c, b, A])
        DNAA = poly.polyroots(coeff)
        if DNAA[1] < DComp:
            b = (AsComp + AsTens) * MR
            c = -(AsComp * DComp + AsTens * DTens) * MR
            coeff = np.array([c, b, A])
            DNAA = poly.polyroots(coeff)
        DNA0 = DNAA[1]                    
    # Cracking stress and moment
                                    
        if Fct == -1:
            fct3600 = 0.6 * Fc ** 0.5
            if Fc <= 50:
                fct_EC2 = 0.3 * Fc ** (2 / 3)
            else:
                fct_EC2 = 2.12 * log(1 + Fc / 10)
        else:
            fct3600 = Fct
            fct_EC2 = Fct
                                        
        ANett = Depth * W + NMR * (AsTens + AsComp)
        CDepth = (NMR * (AsTens * DTens + AsComp * DComp) + W * Depth ** 2 / 2) / ANett
        Ig = (NMR * (AsTens * (CDepth - DTens) ** 2 + AsComp * (CDepth - DComp) ** 2) + W * (Depth ** 3 / 12 + Depth * (CDepth - Depth / 2) ** 2))
        ZConc = Ig / ((Depth - CDepth) * 1000000000.)
        P = AsTens / (W * (Depth - CovTens - Diatens / 2))
        Pcw = P * AsComp / AsTens
        if CodeVer == 2:
            Fcs = ((3.5 * P - 1.12 * Pcw) / (1 + 50 * P)) * Es * Epscs / 1000000.
        else:    
            Fcs = ((2.5 * P - 0.8 * Pcw) / (1 + 50 * P)) * Es * Epscs / 1000000.
                                        
        # AS3600 cracking moment including shrinkage
        Mcr3600a = (fct3600 - Fcs + (NettAx * 1000) / (Depth * W)) * ZConc * 1000
        # AS3600 cracking moment neglecting shrinkage
        Mcr3600b = (fct3600 + (NettAx * 1000) / (Depth * W)) * ZConc * 1000
        if Mcr_Ec2 == 0: Mcr_Ec2 = (fct_EC2 + (NettAx * 1000) / (Depth * W)) * ZConc * 1000    # + (NettMom - Mome)
        McrBS5400 = (1 + (NettAx * 1000) / (Depth * W)) * ZConc * 1000
                                        
        I_, X = EStressI(NettAx, NettMom, Axin, i, Depth, DNA0, DComp, AsComp, AsTens, DTens, MR, NMR, W, SRF, Ec, Es, E_1, E_2)
        
                                            
# printres:
                                    
    # Concrete stress at compression face
                                    
        SigC = (NettMom * 1000000 + NettAx * 1000 * (X - Depth / 2)) * X / I_
                                        
        # strains
        strc = SigC / Ec
        Strscomp = strc * (1 - DComp / X)
        Strstens = strc * (1 - DTens / X)
        Strctens = strc * (1 - Depth / X)
        if Epssbot!= 0 or Epsstop!= 0:
            if mSign == 1:
                Strscomp = Strscomp - Epsstop
                Strstens = Strstens - Epssbot
            else:
                Strscomp = Strscomp - Epssbot
                Strstens = Strstens - Epsstop

#         # other stresses
# ZeroLoad:
        Sigscomp = Strscomp * Es
        # if DComp < X: Sigscomp = Sigscomp * srf
        Sigstens = Strstens * Es
        # if DTens < X: Sigstens = Sigstens * srf
        Sigctens = Strctens * Ec
        if Sigctens < 0: Sigctens = 0
                                        
        #   Forces
                                        
        PScomp = Sigscomp * AsComp / 1000
        PStens = Sigstens * AsTens / 1000
        Pgross = 0
        if X > 0: Pgross = SigC / 2 * W * X / 1000
        if Sigctens > 0: Pgross = (SigC + Sigctens) / 2 * W * Depth / 1000
        if DComp < X:
            PcAdjComp = AsComp * (strc * (1 - DComp / X)) * Ec / 1000
            Pc = Pgross - PcAdjComp
            if DTens < X:
                PcAdjTens = AsTens * (strc * (1 - DTens / X)) * Ec / 1000
                Pc = Pc - PcAdjTens
        else:
            Pc = Pgross
        PTot = Pc + PScomp + PStens
                                        
        # Moments
        LAc = -X / 3 + Depth / 2
        LAccomp = Depth / 6
        LActens = -Depth / 6
        LAstens = -DTens + Depth / 2
        LAscomp = -DComp + Depth / 2
                                        
        Mscomp = PScomp * LAscomp / 1000
        Mstens = PStens * LAstens / 1000
                                        
        Mc = Pgross * LAc / 1000
        if Sigctens > 0: Mc = W / 1000 * Depth / 2 * (SigC * LAccomp + Sigctens * LActens) / 1000
        if DComp < X:
            Mc = Mc - PcAdjComp * LAscomp / 1000
            if DTens < X: Mc = Mc - PcAdjTens * LAstens / 1000
                                        
        Mtot = Mc + Mscomp + Mstens
        LAc = 0
        if Pc > 0: LAc = (Mc / Pc) * 1000

        if type(CrackedA) == np.ndarray:
            Cracked = CrackedA[i]
        else:
            Cracked = False
                                        
                                        
        if Out1 == 1:
            if mSign == 1: 
                EStressA[i, 0] = SigC 
                EStressA[i, 1] = Sigscomp
                EStressA[i, 2] = Sigstens
                EStressA[i, 3] = Sigctens
            else: 
                EStressA[i, 0] = Sigctens 
                EStressA[i, 1] = Sigstens 
                EStressA[i, 2] = Sigscomp 
                EStressA[i, 3] = SigC
            if Out2 > 0 and Out2 < 5: 
                EStressA[i, 0] = EStressA[i, Out2-1]
                                        
            if Out2 > 4:
                if Out2 == 5:
                    if code == 1 or code == 2:
                        if Diatens >= 20 or Depth > 300 or code == 2:
                            MaxTens = 760 - 173 * log(Diatens)
                        else:
                            MaxTens = 580 - 114 * log(Diatens)
                        
                        MaxTens2 = 400 - 0.8 * (W / NumTens)
                        if MaxTens2 > MaxTens: MaxTens = MaxTens2
                        EStressA[i, 0] = MaxTens
                    else:
                        EStressA[i, 0] = 'AS 3600 and 5100 only'
                                            
                elif Out2 == 6:
                    if code == 2:
                        MaxTens = 575 - 130 * log(Diatens)
                        MaxTens2 = 320 - 0.8 * (W / NumTens)
                        if MaxTens2 > MaxTens: MaxTens = MaxTens2
                        EStressA[i, 0] = MaxTens
                    else:
                        EStressA[i, 0] = 'AS 5100 only'
            
                                            
                else: 
                    EStressA[i, 0] = 'xlErrNA'
                                                                                
        elif Out1 == 2:
            if mSign == 1: 
                EStressA[i, 0] = strc 
                EStressA[i, 1] = Strscomp
                EStressA[i, 2] = Strstens
                EStressA[i, 3] = Strctens
            else: 
                EStressA[i, 0] = Strctens
                EStressA[i, 1] = Strstens
                EStressA[i, 2] = Strscomp
                EStressA[i, 3] = strc
            EStressA[i, 4] = (strc - Strctens) / (Depth) * mSign * 1000
                                        
            if Out2 > 0 and Out2 < 6: 
                EStressA[i, 0] = EStressA[i, Out2-1]
            else: 
                EStressA[i, 0] = 'xlErrNA'
                                        
        elif Out1 == 3:
            EStressA[i, 0] = Pc
            if mSign == 1: 
                EStressA[i, 1] = PScomp 
                EStressA[i, 2] = PStens
            else:
                EStressA[i, 1] = PStens
                EStressA[i, 2] = PScomp
            EStressA[i, 3] = PTot            
            if Out2 > 0 and Out2 < 5: 
                EStressA[i, 0] = EStressA[i, Out2-1]
            else: 
                EStressA[i, 0] = 'xlErrNA'
                               
        elif Out1 == 4: 
            EStressA[i, 0] = Mc * mSign 
            if mSign == 1: 
                EStressA[i, 1] = Mscomp
                EStressA[i, 2] = Mstens 
            else: 
                EStressA[i, 1] = -Mstens
                EStressA[i, 2] = -Mscomp 
            EStressA[i, 3] = Mtot * mSign
            if Out2 > 0 and Out2 < 5: 
                EStressA[i, 0] = EStressA[i, Out2-1]
            else:
                EStressA[i, 0] = 'xlErrNA'
            
                                        
        elif Out1 == 5:
            EStressA[i, 0:9] = np.array([X, LAc, mSign, fct3600, Mcr3600a, Mcr3600b, fct_EC2, Mcr_Ec2, McrBS5400])
            
            if Out2 > 0 and Out2 < 10: 
                EStressA[i, 0] = EStressA[i, Out2-1]
            elif Out2 > 0:
                EStressA[i, 0] = 'xlErrNA'
                                        
        elif Out1 == 6: 
            EStressA[i, 0:14] = np.array([W, Depth, DiaBot, NumBot, CovBot, DiaTop, NumTop, CovTop, Fc, Fys, Es, Ec, NettAx, NettMom])
            
            if Out2 > 0 and Out2 < 15: 
                EStressA[i, 0] = EStressA[i, Out2-1]
            elif Out2 > 0:
                EStressA[i, 0] = 'xlErrNA'
                                        
        elif Out1 == 7: 
            ResA = np.array([AsComp, AsTens, DComp, DTens, Maxcomp, Maxcompmom, MaxTens, Maxtensmom, mSign, Ig, ANett, CDepth, PSTotal, PSMoment])
            if Out2 == 0:
                EStressA = np.zeros((14, 1))
                EStressA[:, 0] = ResA[:]
            elif Out2 > 0 and Out2 < 15:
                EStressA[i, 0] = ResA[Out2-1]
            elif Out2 > 0:
                EStressA[i, 0] = 'xlErrNA'
                                        
        elif Out1 == 8:            
            if code == 4 or code == 5:
                if NettMom < Mcr3600b:
                    EStressA[i, 0] = 0
                else:
                    Kbth = 3.8 * Depth * W
                    Tensdepth = Depth - X
                    if Tensdepth <= 0:
                        EStressA[i, 0] = 0
                    else:
                        TensstrArea = -Strstens * AsTens
                        if TensstrArea == 0:
                            Str_m = -Strctens
                        else:
                            Str_m1 = -Strctens - ((Kbth) / (TensstrArea) * (1 - Mq_Md) * 0.000000001)
                                            
                            Str_m2 = -Strctens
                            if Str_m1 < Str_m2: 
                                Str_m = Str_m1 
                            else: 
                                Str_m = Str_m2
                                            
                        acr = ((CovTens + Diatens / 2) ** 2 + (W / NumTens / 2) ** 2) ** 0.5 - Diatens / 2
                                            
                        EStressA[i, 0] = (3 * acr * Str_m / (1 + 2 * (acr - CovTens) / (Tensdepth)))
                                            
                    if EStressA[i, 0] < 0: EStressA[i, 0] = 0
                                            
            elif code == 1 or code == 3 or code == 6 or code == 12 or code == 13: # or code == 14:
          #  k_t = Out2 - int(Out2)
                try:
                    Phic = EStressin[16]
                except:
                    Phic = 2.5
                if code == 1: # or code == 14:
                    Out = 1
                    if Out2 <= 0: Out = Out2
                    if Momin[i] >= 0: 
                        Ast = Asbot 
                    else: 
                        Ast = Astop
                    if Ast / (Depth * W) >= 0.005:
                        Beta = 1.
                    else:
                        Beta = 0.6
                    if CodeVer == 1:
                        Estressa1 = AS3600Curve(NettMom, NettAx, Ax, Mome, X, Strctens, strc, W, Depth, AsComp, DTens, DComp, AsTens, Diatens, EComp, Cracked, Igc, \
                            Sigstens, Ec, Es, Phic, mSign, Mcr3600a, Mcr3600b, fct3600, Beta, Strscomp, Strstens, CDepth, ANett, Epsstop, Epssbot, Epscs
                            , Out)
                    else:
                            Estressa1 = AS3600Curve2(NettMom, NettAx, Ax, Mome, X, Strctens, strc, W, Depth, AsComp, DTens, DComp, AsTens, Diatens, EComp, Cracked, Igc, \
                            Sigstens, Ec, Es, Phic, mSign, Mcr3600a, Mcr3600b, fct3600, Beta, Strscomp, Strstens, CDepth, ANett, Epsstop, Epssbot, Epscs
                            , Out)
                    if Out == 0: return Estressa1
                elif code == 3:
                    Estressa1 = EC2Curve(NettMom, NettAx, Ax, Mome, X, Strctens, strc, W, Depth, AsComp, DTens, DComp, AsTens, Diatens, EComp, Cracked, Ig, \
                        Sigstens, Ec, Es, MR, mSign, Mcr_Ec2, fct_EC2, k_t, Beta, Strscomp, Strstens, CDepth, ANett, Epsstop, Epssbot, Epscs)
                elif code == 6:
                    Estressa1 = MCCurve(NettMom, NettAx, Ax, Mome, X, Strctens, strc, W, Depth, AsComp, DTens, DComp, AsTens, Diatens, EComp, Cracked, Ig, \
                        Sigstens, Ec, Es, MR, mSign, Mcr_Ec2, fct_EC2, k_t, Beta, Strscomp, Strstens, CDepth, ANett, Epsstop, Epssbot, Epscs, int(Out2))
                elif code == 12:
                    BStar = 12 * Diatens * NumTens
                    if BStar > W: BStar = W
                    
                    if EStressin[14] > 0: 
                        K_1 = EStressin[14] 
                    else: 
                        K_1 = 1
                    return GTCCurve(NettMom, NettAx, Ax, Mome, X, Strctens, strc, Depth, DTens, DComp, AsTens, Diatens, EComp, Cracked, Ig, \
                        Sigstens, Ec, Es, Phic, mSign, Mcr_Ec2, fct_EC2, Epscs / 1000000, Strscomp, Strstens, CDepth, BStar, Epsstop, Epssbot, Epscs, K_1, int(Out2))
                    
                elif code == 13:
                    return CTCCurve(NettMom, NettAx, Ax, Mome, X, Strctens, strc, Depth, W, DTens, DComp, AsTens, Diatens, EComp, Cracked, Ig, \
                        Sigstens, Ec, Es, mSign, Mcr_Ec2, fct_EC2, Epscs / 1000000, Strscomp, Strstens, CDepth, Epsstop, Epssbot, Epscs, int(Out2))
                
                if Out2 >= 1:
                    if isinstance(Estressa1, np.ndarray):
                        EStressA[i, 0] = Estressa1[0, int(Out2)-1]
                else:
                    try:
                        numcols = Estressa1.shape[1]  
                        EStressA = np.zeros((numcols, NumAx)) # Check limits
                        EStressA[:, i] = Estressa1[0,:]
                    except:
                        EStressA = Estressa1
                                                        
        elif Out1 == 9:
            EStressA[i, 0] = strc
            EStressA[i, 1] = PTot
            EStressA[i, 2] = Mtot
            if abs(Momin[i]) > Mcr_Ec2 or Cracked == True:
                if mSign == 1: 
                    EStressA[i, 3] = X 
                else: 
                    EStressA[i, 3] = Depth - X
            else:
                EStressA[i, 3] = CDepth
            
            EStressA[i, 4] = fct_EC2
            EStressA[i, 5] = mSign
            EStressA[i, 6] = Ig
            EStressA[i, 7] = (strc - Strctens) / (Depth) * mSign * 1000
            EStressA[i, 8] = Strctens
            EStressA[i, 9] = Mcr_Ec2
            if mSign == 1: 
                EStressA[i, 10] = X
                EStressA[i, 11] = Sigscomp 
                EStressA[i, 12] = Sigstens
            else: 
                EStressA[i, 3] = Depth - X
                EStressA[i, 11] = Sigstens
                EStressA[i, 12] = Sigscomp
            if Out2 >= 1:
                EStressA[i, 0] = EStressA[i, Out2-1]  
        else: 
            EStressA[i, 0] = 'xlErrNA'
                                                                                
    return EStressA

@xl_func
@xl_arg('EStressin', 'numpy_column<var>')
@xl_arg('Axin', 'numpy_column')
@xl_arg('Momin', 'numpy_column')
@xl_arg('Out1', 'int')
@xl_arg('Out2', 'float')
@xl_arg('SectionA', 'numpy_array', ndim = 2)
@xl_arg('Code', 'int')
@xl_arg('Prestress', 'numpy_column<var>')
@xl_return('numpy_array<var>')
def py_EstressCap(EStressin, Axin, Out1, Out2, Allowstress = 0., mSign  = 1, Prestress = [], Code = 1, DepthA = []):
    # Dim ECells As Variant, EStressA() As Variant, PStressA As Variant, PStress1 As Double, Epssbot As Double, Epsstop As Double
    # Dim PSMoment As Double, PSTotal As Double, PSForce As Double, NettMom As Double, NettAx As Double, Ax As Variant
    # Dim DiaBot As Double, NumBot As Double, CovBot As Double
    # Dim DiaTop As Double, NumTop As Double, CovTop As Double
    # Dim CovTens As Double, NumTens As Double, Diatens As Double
    # Dim Astop As Double, Asbot As Double, Dtop As Double, DBot As Double
    # Dim Fc As Double, Fys As Double, Es As Double, Eys As Double, Ec As Double
    # Dim X As Variant, SigC As Variant, Pc As Variant, Pgross As Variant
    # Dim LAc As Double, LAstens As Double, LAscomp As Double
    # Dim NMR As Double, SRF As Double
    # Dim Sigctens As Double, strc As Double, Strscomp As Double
    # Dim Strstens As Double, Strctens As Double, Sigscomp As Double
    # Dim Sigstens As Double
                                        
    # Dim A As Double, b As Double, c As Double
    # Dim Pscomp As Double, Pstens As Double, PTot As Double, LAccomp As Double, LActens As Double, Mc As Double
    # Dim Mscomp As Double, Mstens As Double, Mtot As Double
    # Dim Maxcomp As Double, MaxTens As Double, Maxcompmom As Double, Maxtensmom As Double
                                        
    # Dim Fct As Double, fct3600 As Double, Mcr3600a As Double, Mcr3600b As Double
    # Dim fct_EC2 As Double, Mcr_Ec2 As Double, McrBS5400 As Double
    # Dim Ig As Double, MaxTens2 As Double, Epscs As Double
    # Dim PcAdjComp As Double, PcAdjTens As Double
    # Dim i As Long, Pctot As Double
                                        
    # ' Const MinAx As Double = 0.1
    ECells = EStressin
    if type(Prestress) == np.ndarray:
        PStressA = Prestress
        PStress1 = PStressA[1]
    
    if type(DepthA) == np.ndarray:
        Depth = DepthA[0]
                                            
    W = ECells[0]
    if type(DepthA) != np.ndarray: Depth = ECells[1]
    DiaBot = ECells[5]
    NumBot = ECells[6]
    CovBot = ECells[7]
    DiaTop = ECells[2]
    NumTop = ECells[3]
    CovTop = ECells[4]
    Fc = ECells[8]
    Fys = ECells[9]
    Es = ECells[10]
    Ec = ECells[11]
    Fct = ECells[12]
    Epscs = ECells[13]
                                        
                                        
    EStressA = np.zeros((Axin.shape[0], 10))
    i = -1                                   
    for Ax in Axin:
        i = i + 1
        if type(DepthA) == np.ndarray: Depth = DepthA[i,0]
                                        
                                        
        DBot = Depth - (CovBot + DiaBot / 2)
        Dtop = CovTop + DiaTop / 2
                                        
        Asbot = NumBot * (DiaBot / 2) ** 2 * np.pi
        Astop = NumTop * (DiaTop / 2) ** 2 * np.pi 
        Eys = Fys / Es
                                        
        MR = Es / Ec
        NMR = Es / Ec - 1
        SRF = 1 - Ec / Es
        Ig = Depth ** 3 * W / (12 * 1000000000000.)
                                        
        X = 0
        Sigctens = 0
                                        
        # Calculate Prestress force and prestress moment
        PSMoment = 0.
        PSTotal = 0.
        Epsstop = 0.
        Epssbot = 0.
        if type(Prestress) == np.ndarray:
           
                                        
            if PStressA[0,0] != 0:
                Epsstop = PStressA[0,0] / Es
                PSForce = PStressA[0,0] * Astop / 1000
                PSMoment = PSForce * (Depth / 2 - Dtop) / 1000   # Moment about conc centroid
                PSTotal = PSForce
            
            if PStressA[1,0] != 0:
                Epssbot = PStressA[1, 0] / Es
                PSForce = PStressA[1, 0] * Asbot / 1000
                PSMoment = PSMoment + PSForce * (Depth / 2 - DBot) / 1000     # Moment about conc centroid
                PSTotal = PSTotal + PSForce
        NettAx = Ax + PSTotal
                                        
                                        
        if mSign == 1 :
            DComp = Dtop
            DTens = DBot
                                        
            AsComp = Astop
            AsTens = Asbot
                                        
                                        
            CovTens = CovBot
            NumTens = NumBot
            Diatens = DiaBot
        
                                        
        if mSign == -1:
            DComp = Depth - DBot
            DTens = Depth - Dtop
                                        
            AsComp = Asbot
            AsTens = Astop
                                        
            CovTens = CovTop
            NumTens = NumTop
            Diatens = DiaTop
        
                                        
        if Allowstress == 0:
            if Code == 1:
                if Diatens >= 20 or Depth > 300 or Code == 2:
                    Allowstress = 760 - 173 * np.log(Diatens)
                else:
                    Allowstress = 580 - 114 * np.log(Diatens)
                
                MaxTens2 = 400 - 0.8 * (W / NumTens)
                if MaxTens2 > Allowstress:
                    Allowstress = MaxTens2
                # else:
                #     EStressA[i, 0] = 'xlErrNA'
                
            elif Code == 2:
                Allowstress = 575 - 130 * np.log(Diatens)
                MaxTens2 = 320 - 0.8 * (W / NumTens)
                if MaxTens2 > Allowstress:
                    Allowstress = MaxTens2
                # else:
                #     EStressA[i, 0] = 'xlErrNA'

                                        
        Pstens = Allowstress * AsTens
        Strstens = -Allowstress / Es
        Pctot = NettAx * 1000 + Pstens
        A = W * Ec / 2
        b = -(Pctot / Strstens - AsComp * (Es - Ec))
        c = -AsComp * DComp * (Es - Ec) + Pctot * DTens / Strstens
                                        
        roots = poly.polyroots(np.array([c, b, A]))
        X = roots[1]
                                        
        if X < DComp:
            b = -(Pctot / Strstens - AsComp * Es)
            c = -AsComp * DComp * Es + Pctot * DTens / Strstens
    
                                        
        roots = poly.polyroots(np.array([c, b, A]))
        X = roots[1]
                                        
                                        
        #  strains
                                        
        strc = Strstens * (X / (X - DTens))
                                        
        Strscomp = Strstens * ((X - DComp) / (X - DTens))
                                        
        Strctens = strc * (1 - Depth / X)
                                        
        if Epssbot != 0 or Epsstop != 0:
            if mSign == 1:
                Strscomp = Strscomp - Epsstop
                Strstens = Strstens - Epssbot
            else:
                Strscomp = Strscomp - Epssbot
                Strstens = Strstens - Epsstop
                                        
        # Concrete stress at compression face
                                        
        SigC = strc * Ec
                                        
        Sigscomp = Strscomp * Es
        #  If DComp < X Then Sigscomp = Sigscomp * srf
        Sigstens = Strstens * Es
        #  If DTens < X Then Sigstens = Sigstens * srf
        Sigctens = Strctens * Ec
        if Sigctens < 0: Sigctens = 0
                                        
        # '   Forces
                                        
        Pscomp = Sigscomp * AsComp / 1000
        Pstens = Sigstens * AsTens / 1000
        Pgross = 0
        if X > 0: Pgross = SigC / 2 * W * X / 1000
        if Sigctens > 0 : Pgross = (SigC + Sigctens) / 2 * W * Depth / 1000
        if DComp < X :
            PcAdjComp = AsComp * (strc * (1 - DComp / X)) * Ec / 1000
            Pc = Pgross - PcAdjComp
            if DTens < X :
                PcAdjTens = AsTens * (strc * (1 - DTens / X)) * Ec / 1000
                Pc = Pc - PcAdjTens
        
        else:
            Pc = Pgross
        
        PTot = Pc + Pscomp + Pstens
                                        
        # ' Moments
        LAc = -X / 3 + Depth / 2
        LAccomp = Depth / 6
        LActens = -Depth / 6
        LAstens = -DTens + Depth / 2
        LAscomp = -DComp + Depth / 2
                                        
        Mscomp = Pscomp * LAscomp / 1000
        Mstens = Pstens * LAstens / 1000
                                        
        Mc = Pgross * LAc / 1000
        if Sigctens > 0 : Mc = W / 1000 * Depth / 2 * (SigC * LAccomp + Sigctens * LActens) / 1000
        if DComp < X :
            Mc = Mc - PcAdjComp * LAscomp / 1000
            if DTens < X : Mc = Mc - PcAdjTens * LAstens / 1000
                                        
        Mtot = Mc + Mscomp + Mstens
        LAc = 0
        if Pc > 0 : LAc = (Mc / Pc) * 1000
                                        
        try:                              
            if Out1 == 1:
                if mSign == 1 : 
                    EStressA[i, 0] = SigC 
                    EStressA[i, 1] = Sigscomp
                    EStressA[i, 2] = Sigstens
                    EStressA[i, 3] = Sigctens
                else: 
                    EStressA[i, 0] = Sigctens
                    EStressA[i, 1] = Sigstens
                    EStressA[i, 2] = Sigscomp
                    EStressA[i, 3] = SigC
                if Out2 > 1 and Out2 < 5 : 
                    EStressA[i, 0] = EStressA[i, int(Out2-1)]
                                            
                                            
                                            
            elif Out1 == 2:
                if mSign == 1 : 
                    EStressA[i, 0] = strc 
                    EStressA[i, 1] = Strscomp
                    EStressA[i, 2] = Strstens
                    EStressA[i, 3] = Strctens
                else: 
                    EStressA[i, 0] = Strctens
                    EStressA[i, 1] = Strstens
                    EStressA[i, 2] = Strscomp
                    EStressA[i, 3] = strc
                EStressA[i, 4] = (strc - Strctens) / (Depth) * mSign * 1000
                                            
                if Out2 > 1 and Out2 < 6 : EStressA[i, 0] = EStressA[i, int(Out2-1)]
                                            
            elif Out1 ==  3: 
                if Out2  == 1: 
                    EStressA[i, 0] = Pc
                elif Out2  ==  2: 
                    if mSign == 1 : 
                        EStressA[i, 0] = Pscomp 
                    else: 
                        EStressA[i, 0] = Pstens
                elif Out2  ==  3: 
                    if mSign == 1 : 
                        EStressA[i, 0] = Pstens 
                    else: 
                        EStressA[i, 0] = Pscomp
                elif Out2  ==   4: 
                    EStressA[i, 0] = PTot
                # else: 
                #     EStressA[i, 0] = 'xlErrNA'
                
                                            
            elif Out1 ==  4: 
                if Out2 == 1: 
                    EStressA[i, 0] = Mc * mSign
                elif Out2 == 2: 
                    if mSign == 1 : 
                        EStressA[i, 0] = Mscomp 
                    else: 
                        EStressA[i, 0] = -Mstens
                elif Out2 == 3: 
                    if mSign == 1 : 
                        EStressA[i, 0] = Mstens 
                    else: 
                        EStressA[i, 0] = -Mscomp
                elif Out2 == 4: 
                    EStressA[i, 0] = Mtot * mSign
                # else: 
                #     EStressA[i, 0] = 'xlErrNA'
                
                                            
            elif Out1 ==  5:
                if Out2 ==1: 
                    EStressA[i, 0] = X
                elif Out2 == 2: 
                    EStressA[i, 0] = LAc
                elif Out2 == 3: 
                    EStressA[i, 0] = mSign
                # elif Out2 == 4: 
                #     EStressA[i, 0] = fct3600
                # elif Out2 == 5: 
                #     EStressA[i, 0] = Mcr3600a
                # elif Out2 ==  6: 
                #     EStressA[i, 0] = Mcr3600b
                # elif Out2 ==  7: 
                #     EStressA[i, 0] = fct_EC2
                # elif Out2 ==  8: 
                #     EStressA[i, 0] = Mcr_Ec2
                # elif Out2 ==  9: 
                #     EStressA[i, 0] = McrBS5400
                # else: 
                #     EStressA[i, 0] = 'xlErrNA'
                                            
            elif Out1 ==  6: 
                if Out2  == 1: 
                    EStressA[i, 0] = W
                elif Out2 == 2: 
                    EStressA[i, 0] = Depth
                elif Out2 == 3: 
                    EStressA[i, 0] = DiaBot
                elif Out2 == 4: 
                    EStressA[i, 0] = NumBot
                elif Out2 == 5: 
                    EStressA[i, 0] = CovBot
                elif Out2 == 6: 
                    EStressA[i, 0] = DiaTop
                elif Out2 == 7: 
                    EStressA[i, 0] = NumTop
                elif Out2 == 8: 
                    EStressA[i, 0] = CovTop
                elif Out2 == 9: 
                    EStressA[i, 0] = Fc
                elif Out2 == 10: 
                    EStressA[i, 0] = Fys
                elif Out2 == 11: 
                    EStressA[i, 0] = Es
                elif Out2 == 12: 
                    EStressA[i, 0] = Ec
                elif Out2 == 13: 
                    EStressA[i, 0] = NettAx
                # elif Out2 == 14: 
                #     EStressA[i, 0] = NettMom
                # else: 
                #     EStressA[i, 0] = 'xlErrNA'
                                            
                                            
            elif Out1 ==  7: 
                if Out2 == 1: 
                    EStressA[i, 0] = AsComp
                elif Out2 == 2: 
                    EStressA[i, 0] = AsTens
                elif Out2 == 3: 
                    EStressA[i, 0] = DComp
                elif Out2 == 4: 
                    EStressA[i, 0] = DTens
                # elif Out2 == 5: 
                #     EStressA[i, 0] = Maxcomp
                # elif Out2 == 6: 
                #     EStressA[i, 0] = Maxcompmom
                # elif Out2 == 7: 
                #     EStressA[i, 0] = MaxTens
                # elif Out2 == 8: 
                #     EStressA[i, 0] = Maxtensmom
                # elif Out2 == 9: 
                #     EStressA[i, 0] = mSign
            #     else: 
            #         EStressA[i, 0] = 'xlErrNA'
                                            
            # else: EStressA[i, 0] = 'xlErrNA'
    
                                        
        except:
            EStressA[i, 0] = 0 #CVErr(xlErrValue)
                                        
                            
                                        
    return EStressA
                                        


def EStressMaxAx(W , Depth , Fc , Asbot, Astop, NMR, Dtop, DBot, NettAx, NettMom, Fys, CovBot, NumBot, DiaBot, CovTop, NumTop, DiaTop):
    # DComp, DTens, AsComp, AsTens, CovTens, NumTens, Diatens                                    
    Maxcomp = ((W * Depth) * Fc + (Asbot + Astop) * Fc * NMR) / 1000
    Maxcompmom = (Astop * (Depth / 2 - Dtop) + Asbot * (Depth / 2 - DBot)) * Fc * NMR / 1000000
    EComp = (Maxcompmom / Maxcomp)
                                    
    MaxTens = -(Asbot + Astop) * Fys / 1000
    Maxtensmom = -(Astop * (Depth / 2 - Dtop) + Asbot * (Depth / 2 - DBot)) * Fys / 1000000
    ETens = Maxtensmom / MaxTens
                                    
    mSign = 1
    EAct = 0.                                                    
    if NettAx != 0:
        EAct = NettMom / NettAx
                                    
        if NettAx < 0:
            if EAct < ETens:
                mSign = 1
            else:
                mSign = -1
        else:
            if EAct > EComp:
                mSign = 1
            else:
                mSign = -1
                                    
    if NettAx == 0 and NettMom != 0: mSign = NettMom / abs(NettMom)
                                    
    if mSign == 1:
        DComp = Dtop
        DTens = DBot
                                    
        AsComp = Astop
        AsTens = Asbot
                                    
        CovTens = CovBot
        NumTens = NumBot
        Diatens = DiaBot
                                    
    elif mSign == -1:
        DComp = Depth - DBot
        DTens = Depth - Dtop
                                    
        AsComp = Asbot
        AsTens = Astop
                                    
        CovTens = CovTop
        NumTens = NumTop
        Diatens = DiaTop
                                    
    NettMom = NettMom * mSign
    E_1 = 0. 
    E_2 = 0. 
    if NettAx!= 0:
        E_1 = NettMom * 1000 / NettAx
        E_2 = E_1 - Depth / 2
    
    return Maxcomp, Maxcompmom, MaxTens, Maxtensmom, EComp, ETens, mSign, DComp, DTens, AsComp, AsTens, CovTens, NumTens, Diatens, E_1, E_2, NettMom


def EStressI(NettAx, NettMom, Axin, i, Depth, DNA0, DComp, AsComp, AsTens, DTens, MR, NMR, W, SRF, Ec, Es, E_1 = 0., E_2 = 0.):
# Effective I value for cracked section
# Dim I_ As Double, A1 As Double, A2 As Double, A3 As Double, Layer As Long
# Dim A As Double, b As Double, c As Double, D As Double, numrealroots, root1, root2, root3, ANett, CDepth, IConc, Zt, Zb
# Dim SigComp, SigTens
    # E_1 = 0
    # E_2 = 0                                    
    if NettAx == 0:
        X = DNA0
                                        
        if X < DComp:
            I_ = (AsComp * (X - DComp)** 2 + AsTens * (X - DTens)** 2) * MR + W * X** 3 / 3
        else:
            I_ = (AsComp * SRF * (X - DComp)** 2 + AsTens * (X - DTens)** 2) * MR + W * X** 3 / 3                                    
    else:
        if abs(NettAx) < Minaxld:
            if NettAx >= 0: 
                NettAx = Minaxld 
            else: 
                NettAx = -Minaxld
            E_1 = NettMom * 1000 / NettAx
            E_2 = E_1 - Depth / 2
                                    
        A1 = AsTens * (Depth / 2 - DTens)
        A2 = AsComp * (Depth / 2 - DComp)
        A3 = W / 2 * (Ec / Es)
                                    
        Layer = 0                  
        # NA on top face                                    
        if NettAx < 0:
            Q_ = AsComp * -DComp + AsTens * -DTens
            I_ = AsComp * DComp** 2 + AsTens * DTens** 2
            EccL = I_ / Q_
            if E_2 >= EccL:
                Layer = 1
        if Layer == 0:                                                        
            # NA at top steel
            Q_ = AsTens * (DComp - DTens) * MR + W * DComp** 2 / 2
            I_ = AsTens * (DComp - DTens)** 2 * MR + W * DComp** 3 / 3
            EccL = I_ / Q_ - DComp
            if NettAx > 0:
                if (DComp > DNA0 and E_2 >= EccL) or (DComp < DNA0 and E_2 <= EccL):
                    Layer = 2
                                
            else:
                if (DComp > DNA0 and E_2 <= EccL) or (DComp < DNA0 and E_2 >= EccL):
                    Layer = 2
        if Layer == 0:                                    
        # NA at bottom steel
            Q_ = AsComp * (DTens - DComp) * (MR - 1) + W * DTens** 2 / 2
            I_ = AsComp * (DTens - DComp)** 2 * (MR - 1) + W * DTens** 3 / 3
            EccL = I_ / Q_ - DTens
            if NettAx > 0:
                if E_2 >= EccL:
                    Layer =  3
            else:
                if E_2 <= EccL:
                    Layer =  3
        if Layer == 0:                                    
        # NA at bottom face
            Q_ = (AsComp * (Depth - DComp) + AsTens * (Depth - DTens)) * (MR - 1) + W * Depth** 2 / 2
            I_ = (AsComp * (Depth - DComp)** 2 + AsTens * (Depth - DTens)** 2) * (MR - 1) + W * Depth** 3 / 3
            EccL = I_ / Q_ - Depth
            if E_2 >= EccL:
                Layer = 4                              
            else:
                Layer = 5
                                    
        if Layer == 1:
            #   x < 0
                                    
            A = 0
            b = 0
            c = A1 + A2 - E_1 * (AsComp + AsTens)
            D = (E_1 * (AsComp * DComp + AsTens * DTens) - (A1 * DTens + A2 * DComp))
                                    
            X = -D / c
                                    
            I_ = (AsComp * (X - DComp)** 2 + AsTens * (X - DTens)** 2) * MR
                                    
                                    
        elif Layer == 2:
            #   x < dcomp
                                    
            A = -A3 / 3
            b = (A3 * (Depth / 2 - E_1))
            c = A1 + A2 - E_1 * (AsComp + AsTens)
            D = (E_1 * (AsComp * DComp + AsTens * DTens) - (A1 * DTens + A2 * DComp))
            coeff = np.array([D, c, b, A])                        
            roots = poly.polyroots(coeff)
                                    
            if roots[0] > 0 and roots[0] < DComp: 
                X = roots[0].real
            elif roots[1] > 0 and roots[1] < DComp: 
                X = roots[1].real
            elif roots[2] > 0 and roots[2] < DComp: 
                X = roots[2].real
                                    
            I_ = (AsComp * (X - DComp)** 2 + AsTens * (X - DTens)** 2) * MR + W * X** 3 / 3
                                    
        elif Layer ==  3:
            #   dcomp < x < dtens
                                    
            A2 = AsComp * (Depth / 2 - DComp) * SRF
                                    
            A = -A3 / 3
            b = (A3 * (Depth / 2 - E_1))
            c = A1 + A2 - E_1 * (AsComp * SRF + AsTens)
            D = (E_1 * (AsComp * SRF * DComp + AsTens * DTens) - (A1 * DTens + A2 * DComp))
                                    
            coeff = np.array([D, c, b, A])                        
            roots = poly.polyroots(coeff)
                                    
            if roots[0] > 0 and roots[0] < DTens: 
                X = roots[0].real
            elif roots[1] > 0 and roots[1] < DTens: 
                X = roots[1].real
            elif roots[2] > 0 and roots[2] < DTens: 
                X = roots[2].real
                                    
            I_ = (AsComp * (X - DComp)** 2 * SRF + AsTens * (X - DTens)** 2) * MR + W * X** 3 / 3
        
        elif Layer ==  4:
            #   dtens < x < depth
                                    
            A1 = A1 * SRF
            A2 = A2 * SRF
                                    
            A = -A3 / 3
            b = (A3 * (Depth / 2 - E_1))
            c = A1 + A2 - E_1 * (AsComp + AsTens) * SRF
            D = (E_1 * SRF * (AsComp * DComp + AsTens * DTens) - (A1 * DTens + A2 * DComp))
                                    
            coeff = np.array([D, c, b, A])                        
            roots = poly.polyroots(coeff)
                                    
            if roots[0].imag == 0 and roots[0] < Depth: 
                X = roots[0].real
            elif roots[1].imag == 0 and roots[1] < Depth: 
                X = roots[1].real
            elif roots[2].imag == 0 and roots[2] < Depth: 
                X = roots[2].real
                                    
            I_ = (AsComp * (X - DComp)** 2 + AsTens * (X - DTens)** 2) * NMR + W * X** 3 / 3
                                    
        elif Layer ==  5:
            #    x > depth
            # if nettax < 0: W = 0
            ANett = Depth * W + NMR * (AsTens + AsComp)
            CDepth = (NMR * (AsTens * DTens + AsComp * DComp) + W * Depth** 2 / 2) / ANett
            IConc = NMR * (AsTens * (CDepth - DTens)** 2 + AsComp * (CDepth - DComp)** 2) + W * (Depth** 3 / 12 + Depth * (CDepth - Depth / 2)** 2)
            Zt = IConc / CDepth
            Zb = IConc / (CDepth - Depth)
                                    
            SigComp = NettAx * 1000 / ANett + (NettMom * 1000000 + NettAx * 1000 * (CDepth - Depth / 2)) / Zt
            SigTens = NettAx * 1000 / ANett + (NettMom * 1000000 + NettAx * 1000 * (CDepth - Depth / 2)) / Zb
                                    
            if SigComp - SigTens != 0:
                X = abs(Depth * SigComp / (SigComp - SigTens))
            else:
                X = 10000000000#
            
            I_ = (AsComp * (X - DComp)** 2 + AsTens * (X - DTens)** 2) * NMR + W * (Depth** 3 / 12 + (X - Depth / 2)** 2 * Depth)
                                    
                                    
        # Interpolate X for 0 < abs(nettax) < Minaxld
        if abs(NettAx) < Minaxld:
            NettAx = Axin(i, 1)
            X = DNA0 + (X - DNA0) * NettAx / Minaxld
            if X < DComp:
                I_ = (AsComp * (X - DComp)** 2 + AsTens * (X - DTens)** 2) * MR + W * X** 3 / 3
            else:
                I_ = (AsComp * SRF * (X - DComp)** 2 + AsTens * (X - DTens)** 2) * MR + W * X** 3 / 3
    return I_.real, X

def AS3600Curve(NettMom, NettAx, Ax, Mome, X, Strctens, strc, W, Depth, AsComp, DTens, DComp, AsTens, Diatens, EComp, Cracked, Ig, Sigstens ,Ec ,Es ,Phic, \
    mSign, Mcr3600sh, Mcr3600 , fct3600 , Beta, Strscomp, Strstens, CDepth, ANett, Epsstop, Epssbot, Epscs , Out = 1):
# Section curvature and crack width to AS 3600
# Out = 0: Return intermediate crack width calculated value array only
# Out = 1: Return crack width and crack spacing and curvature values
                                        

    i = 0
    if Out < 0:
        EStressA = np.zeros(10)
    else:
        EStressA = np.zeros((1, 13))
    
    K_3 = 3.4
    K_4 = 0.3  # AS 3600 value
    k_t = 0.6  # AS 3600 value (EC2 = 0.6 for short term to 0.4 for long term
    Curve1PS = 0.
    MR = Es / Ec
    Nue = MR * (1 + Phic)
    if abs(NettMom) < Mcr3600sh and Cracked == False and Out < 1:
        EStressA[i] = 0
    else:
        K_1 = 0.8   # High bond bars
        if Strctens - strc < Strctens:
            K_2 = 0.5
        else:
            K_2 = (Strctens + strc) / (2 * Strctens)
                                        
        Dceff = (Depth - DTens) * 2.5
        if Dceff > (Depth - X) / 3: Dceff = (Depth - X) / 3
        if Dceff > Depth / 2: Dceff = Depth / 2
        Aceff = Dceff * W
                                        
        Ppeff = AsTens / Aceff
                                        
        CSpace = K_3 * (Depth - DTens - Diatens / 2) + K_4 * K_1 * K_2 * Diatens / Ppeff
        CSpaceMax = 1.3 * (Depth - X)
        if CSpace > CSpaceMax: CSpace = CSpaceMax
        FctEff = fct3600
                                            
        Epscm = (-Sigstens - (k_t * FctEff / Ppeff) * (1 + Nue * Ppeff)) / Es + Epscs / 1000000#
        if Epscm < 0.6 * -Sigstens / Es: Epscm = 0.6 * -Sigstens / Es
        CWidth = CSpace * Epscm
                                        
        if Out >= 0:
            EStressA[i, 0] = CWidth
            EStressA[i, 1] = CSpace
        else:
            res = [AsTens, Dceff, Aceff, Ppeff, k_t, -Sigstens, FctEff, Epscm, CSpace, CWidth, MR, Es, Epscs]
            # EStressA = np.zeros(10)
            # EStressA[:] = res
            return np.array(res)
                                        
        #Curvature without tension stiffening
        EStressA[i, 2] = (strc - Strctens) / (Depth) * mSign * 1000
    # EStressA(i, 3) = (Strscomp - Strstens) / (Dtens - DComp) * mSign * 1000
                                            
        NettMomC = NettMom - Ax * EComp
        if abs(NettMomC) > Mcr3600sh or Cracked == True:
            
            CrackRatio = abs(Mcr3600sh / NettMomC)
            if CrackRatio > 1: CrackRatio = 1
            Curve1 = EStressA[i, 2]
            Curve1PS = (Strscomp - Strstens) / (DTens - DComp) * mSign * 1000
            Icr = (NettMomC / 1000) / (Curve1 * Ec) * mSign
            if Strscomp > 0 and Strstens > 0:
                Ief = Ig / 1000000000000.
            else:
                Ief = Icr / (1 - (1 - Icr / (Ig / 1000000000000.)) * CrackRatio ** 2)
            #    if Ief > Beta * Ig / 1000000000000#: Ief = Beta * Ig / 1000000000000#
            EStressA[i, 10] = 1 - CrackRatio ** 2 #Icr / Ief
        else:
            Zt = Ig / (CDepth - DComp)
            Zb = Ig / (CDepth - DTens)
                                            
            Strscomp = (NettAx * 1000 / ANett + (NettMom * 1000000 + NettAx * 1000 * (CDepth - Depth / 2)) / Zt) / Ec
            Strstens = (NettAx * 1000 / ANett + (NettMom * 1000000 + NettAx * 1000 * (CDepth - Depth / 2)) / Zb) / Ec
            Curve1 = (Strscomp - Strstens) / (DTens - DComp) * mSign * 1000
                                                    
            #   Uncracked curvature; concrete strain
            EStressA[i, 6] = Curve1
            if Epsstop != 0 or Epssbot != 0:
                if mSign == 1:
                    Strscomp = Strscomp - Epsstop
                    Strstens = Strstens - Epssbot
                else:
                    Strscomp = Strscomp - Epssbot
                    Strstens = Strstens - Epsstop

            #Curvature based on strain in steel
            Curve1PS = (Strscomp - Strstens) / (DTens - DComp) * mSign * 1000
                                                    
            if Strscomp > 0 and Strstens > 0:
                Ief = Ig / 1000000000000#
            else:
                Ief = (NettMomC / 1000) / (Curve1 * Ec)
        
            Icr = Ief
                                                
        #    AS 3600 curvature
        EStressA[i, 3] = (NettMomC / 1000) / (Ief * Ec)
        EStressA[i, 5] = EStressA[i, 3]
        EStressA[i, 7] = (NettMomC) / (Ig / 1000000000 * EStressA[i, 5])
        
        #   Shrink and creep  curvature, AS3600, simplified
        Kcs = 2 - 1.2 * (AsComp / AsTens)
        if Kcs < 0.8: Kcs = 0.8
        EStressA[i, 8] = EStressA[i, 3] * Kcs
        #   Total Curve
        EStressA[i, 9] = EStressA[i, 3] + EStressA[i, 8]
        #   Effective E
        Ief = Ief / (1 + Kcs)
        EStressA[i, 10] = abs(Ec * Ief / (Ig / 1000000000000.))
                                                
        #   Shrink curvature, AS3600, detailed, revised cracking moment
              
        #Curvature based on strain in steel including tension stiffening
        if EStressA[i, 6] == 0:
            EStressA[i, 11] = EStressA[i, 5] + Curve1PS - EStressA[i, 2]
        else:
            EStressA[i, 11] = EStressA[i, 5] + Curve1PS - EStressA[i, 6]

    EStressA[i, 12] = Curve1PS * EStressA[i, 11] #Icr / Ief ' Curve1PS *
    return EStressA
    

def AS3600Curve2(NettMom, NettAx, Ax, Mome, X, Strctens, strc, W, Depth, AsComp, DTens, DComp, AsTens, Diatens, EComp, Cracked, \
    Ig, Sigstens ,Ec ,Es ,Phic, mSign, Mcr3600sh, Mcr3600 , fct3600 , Beta, Strscomp, Strstens, CDepth, ANett, Epsstop, \
    Epssbot, Epscs , Out = 1):
# Section curvature and crack width to AS 3600 draft 2026
# Out = 0: Return intermediate crack width calculated value array only
# Out = 1: Return crack width and crack spacing and curvature values
                                        

    i = 0
    if Out == 0:
        EStressA = np.zeros(10)
    else:
        EStressA = np.zeros((1, 13))
    
    K_3 = 3.4
    K_4 = 0.3  # AS 3600 value
    k_t = 0.6  # AS 3600 value (EC2 = 0.6 for short term to 0.4 for long term
    Curve1PS = 0.
    MR = Es / Ec
    Nue = MR * (1 + Phic)
    if abs(NettMom) < Mcr3600sh and Cracked == False:  # And Out2 < 1:
        EStressA[i, 0] = 0
    else:
        K_1 = 0.8   # High bond bars
        if Strctens - strc < Strctens:
            K_2 = 0.5
        else:
            K_2 = (Strctens + strc) / (2 * Strctens)
                                        
        Dceff = (Depth - DTens) * 2.5
        if Dceff > (Depth - X) / 3: Dceff = (Depth - X) / 3
        if Dceff > Depth / 2: Dceff = Depth / 2
        Aceff = Dceff * W
                                        
        Ppeff = AsTens / Aceff
        # For sections without fibres, so kf1 = 1                                 
        CSpace = K_3 * (Depth - DTens - Diatens / 2) + K_4 * K_1 * K_2 * Diatens / Ppeff
        CSpaceMax = 1.3 * (Depth - X)
        if CSpace > CSpaceMax: CSpace = CSpaceMax
        FctEff = fct3600
                                            
        Epscm = (-Sigstens - (k_t * FctEff / Ppeff) * (1 + Nue * Ppeff))/Es + (1 - 0.5*Nue*Ppeff/(1+Nue*Ppeff)) * Epscs / 1000000#
        if Epscm < 0.6 * -Sigstens / Es: Epscm = 0.6 * -Sigstens / Es
        CWidth = CSpace * Epscm
                                        
        if Out > 0:
            EStressA[i, 0] = CWidth
            EStressA[i, 1] = CSpace
        else:
            res = [AsTens, Dceff, Aceff, Ppeff, k_t, -Sigstens, FctEff, Epscm, CSpace, CWidth, MR, Es, Epscs]
            # EStressA = np.zeros(10)
            # EStressA[:] = res
            return np.array(res)
                                        
        #Curvature without tension stiffening
        EStressA[i, 2] = (strc - Strctens) / (Depth) * mSign * 1000
    # EStressA(i, 3) = (Strscomp - Strstens) / (Dtens - DComp) * mSign * 1000
                                            
        NettMomC = NettMom - Ax * EComp
        if abs(NettMomC) > Mcr3600sh or Cracked == True:
            
            CrackRatio = abs(Mcr3600sh / NettMomC)
            if CrackRatio > 1: CrackRatio = 1
            Curve1 = EStressA[i, 2]
            Curve1PS = (Strscomp - Strstens) / (DTens - DComp) * mSign * 1000
            Icr = (NettMomC / 1000) / (Curve1 * Ec) * mSign
            if Strscomp > 0 and Strstens > 0:
                Ief = Ig / 1000000000000.
            else:
                Ief = Icr / (1 - (1 - Icr / (Ig / 1000000000000.)) * CrackRatio ** 2)
            #    if Ief > Beta * Ig / 1000000000000#: Ief = Beta * Ig / 1000000000000#
            EStressA[i, 10] = 1 - CrackRatio ** 2 #Icr / Ief
        else:
            Zt = Ig / (CDepth - DComp)
            Zb = Ig / (CDepth - DTens)
                                            
            Strscomp = (NettAx * 1000 / ANett + (NettMom * 1000000 + NettAx * 1000 * (CDepth - Depth / 2)) / Zt) / Ec
            Strstens = (NettAx * 1000 / ANett + (NettMom * 1000000 + NettAx * 1000 * (CDepth - Depth / 2)) / Zb) / Ec
            Curve1 = (Strscomp - Strstens) / (DTens - DComp) * mSign * 1000
                                                    
            #   Uncracked curvature; concrete strain
            EStressA[i, 6] = Curve1
            if Epsstop != 0 or Epssbot != 0:
                if mSign == 1:
                    Strscomp = Strscomp - Epsstop
                    Strstens = Strstens - Epssbot
                else:
                    Strscomp = Strscomp - Epssbot
                    Strstens = Strstens - Epsstop

            #Curvature based on strain in steel
            Curve1PS = (Strscomp - Strstens) / (DTens - DComp) * mSign * 1000
                                                    
            if Strscomp > 0 and Strstens > 0:
                Ief = Ig / 1000000000000#
            else:
                Ief = (NettMomC / 1000) / (Curve1 * Ec)
        
            Icr = Ief
                                                
        #    AS 3600 curvature
        EStressA[i, 3] = (NettMomC / 1000) / (Ief * Ec)
        EStressA[i, 5] = EStressA[i, 3]
        EStressA[i, 7] = (NettMomC) / (Ig / 1000000000 * EStressA[i, 5])
        
        #   Shrink and creep  curvature, AS3600, simplified
        Kcs = 2 - 1.2 * (AsComp / AsTens)
        if Kcs < 0.8: Kcs = 0.8
        EStressA[i, 8] = EStressA[i, 3] * Kcs
        #   Total Curve
        EStressA[i, 9] = EStressA[i, 3] + EStressA[i, 8]
        #   Effective E
        Ief = Ief / (1 + Kcs)
        EStressA[i, 10] = abs(Ec * Ief / (Ig / 1000000000000.))
                                                
        #   Shrink curvature, AS3600, detailed, revised cracking moment
              
        #Curvature based on strain in steel including tension stiffening
        if EStressA[i, 6] == 0:
            EStressA[i, 11] = EStressA[i, 5] + Curve1PS - EStressA[i, 2]
        else:
            EStressA[i, 11] = EStressA[i, 5] + Curve1PS - EStressA[i, 6]

    EStressA[i, 12] = Curve1PS * EStressA[i, 11] #Icr / Ief ' Curve1PS *
    return EStressA


def EC2Curve(NettMom, NettAx, Ax, Mome, X, Strctens, strc, W, Depth, \
    AsComp, DTens, DComp, AsTens, Diatens, EComp, Cracked, Ig, \
    Sigstens, Ec, Es, MR, mSign, Mcr_Ec2, fct_EC2, k_t, Beta, \
    Strscomp, Strstens, CDepth, ANett, Epsstop, Epssbot, Epscs, Out = 1):
# ' Section curvature and crack width to EC2
# ' Out = 0: Return intermediate crack width calculated value array only
# ' Out = 1: Return crack width and crack spacing and curvature values
                                        
# Dim EStressA() As Double, K_1 As Double, K_2 As Double, K_3 As Double, K_4 As Double, Dceff As Double, Aceff As Double, Ppeff As Double, CSpace As Double
# Dim CSpaceMax As Double, FctEff As Double, Epscm As Double, CWidth As Double, i As Long, Zeta As Double, NettMomC As Double
# Dim CrackRatio As Double, Curve1 As Double, Curve1PS As Double, Icr As Double, Ief As Double, Zt As Double, Zb As Double
# Dim Sg As Double, Xcr As Double, Sbase As Double, DCent As Double, Scr As Double, Curvesg As Double, Curvescr As Double, Curveseff As Double
                                        
    i = 0
    if Out == 0:
        EStressA = np.zeros((10, 1))
    else:
        EStressA = np.zeros((1, 12))

    K_3 = 3.4
    K_4 = 0.425  # EC2 recommended default values
    # K_t = 0.6 for short term to 0.4 for long term
    if abs(NettMom) < Mcr_Ec2 and Cracked == False:  # And Out2 < 1:
        EStressA[i, 0] = 0
    else:
        K_1 = 0.8   # High bond bars
        if Strctens - strc < Strctens:
            K_2 = 0.5
        else:
            K_2 = (Strctens + strc) / (2 * Strctens)
                                        
        Dceff = (Depth - DTens) * 2.5
        if Dceff > (Depth - X) / 3: Dceff = (Depth - X) / 3
        Aceff = Dceff * W
                                        
        Ppeff = AsTens / Aceff
                                        
        CSpace = K_3 * (Depth - DTens - Diatens / 2) + K_4 * K_1 * K_2 * Diatens / Ppeff
        CSpaceMax = 1.3 * (Depth - X)
        if CSpace > CSpaceMax: CSpace = CSpaceMax
        FctEff = fct_EC2
                                            
        Epscm = (-Sigstens - (k_t * FctEff / Ppeff * (1 + MR * Ppeff))) / Es
        if Epscm < 0.6 * -Sigstens / Es: Epscm = 0.6 * -Sigstens / Es
        CWidth = CSpace * Epscm
                                        
        if Out > 0:
            EStressA[i, 0] = CWidth
            EStressA[i, 1] = CSpace
        else:
            res = np.array([AsTens, Dceff, Aceff, Ppeff, k_t, -Sigstens, FctEff, Epscm, CSpace, CWidth])
            EStressA[0:9, 0] = res[:]
            return EStressA
                                        
        #Curvature without tension stiffening
        EStressA[i, 2] = (strc - Strctens) / (Depth) * mSign * 1000
    # EStressA(i, 3) = (Strscomp - Strstens) / (Dtens - DComp) * mSign * 1000
                                            
        Zeta = 0
        NettMomC = NettMom - Ax * EComp
        if abs(NettMomC) > Mcr_Ec2 or Cracked == True:
            CrackRatio = abs(Mcr_Ec2 / NettMomC)
            if CrackRatio > 1: CrackRatio = 1
            Zeta = 1 - Beta * (CrackRatio) ** 2
            Curve1 = EStressA[i, 2]
            Curve1PS = (Strscomp - Strstens) / (DTens - DComp) * mSign * 1000
            Icr = (NettMomC / 1000) / (Curve1 * Ec) * mSign
            if Strscomp > 0 and Strstens > 0:
                Ief = Ig / 1000000000000. 
            else:
                Ief = Icr / (1 - Beta * (1 - Icr / (Ig / 1000000000000.)) * CrackRatio ** 2)
        # EStressA(i, 11) = 1 - Beta * CrackRatio ** 2 #Icr / Ief
        else:
            Zt = Ig / (CDepth - DComp)
            Zb = Ig / (CDepth - DTens)
                                            
            Strscomp = (NettAx * 1000 / ANett + (NettMom * 1000000 + NettAx * 1000 * (CDepth - Depth / 2)) / Zt) / Ec
            Strstens = (NettAx * 1000 / ANett + (NettMom * 1000000 + NettAx * 1000 * (CDepth - Depth / 2)) / Zb) / Ec
            Curve1 = (Strscomp - Strstens) / (DTens - DComp) * mSign * 1000
                                                    
            #   Uncracked curvature; concrete strain
            EStressA[i, 6] = Curve1
            if Epsstop != 0 or Epssbot != 0:
                if mSign == 1:
                    Strscomp = Strscomp - Epsstop
                    Strstens = Strstens - Epssbot
                else:
                    Strscomp = Strscomp - Epssbot
                    Strstens = Strstens - Epsstop

            #Curvature based on strain in steel
            Curve1PS = (Strscomp - Strstens) / (DTens - DComp) * mSign * 1000
                                                    
            if Strscomp > 0 and Strstens > 0:
                Ief = Ig / 1000000000000.
            else:
                Ief = (NettMomC / 1000) / (Curve1 * Ec)
            Icr = Ief
                                                
        #    EC2 curvature
        EStressA[i, 3] = (NettMomC / 1000) / (Ief * Ec)
                                            
        Sg = (AsTens * (DTens - Depth / 2) - AsComp * (Depth / 2 - DComp)) / 1000000000.
        if abs(NettMom) > Mcr_Ec2:
            Xcr = X
            if Xcr < 0: Xcr = 0
            Sbase = (Es / Ec) * (AsTens * (Depth - DTens) + AsComp * (Depth - DComp)) + W * Xcr * (Depth - Xcr / 2)
            DCent = Depth - Sbase / ((AsTens + AsComp) * (Es / Ec) + W * Xcr)
            Scr = (AsTens * (DTens - DCent) + AsComp * (DComp - DCent)) / 1000000000.
        else:
            Scr = Sg
                                            
        Curvesg = Epscs / 1000000. * Es / Ec * Sg / Ig
                                            
                                            
        Curvescr = Epscs / 1000000. * Es / Ec * Scr / Icr
        Curveseff = Zeta * Curvescr + (1 - Zeta) * Curvesg
                                                
        #   Shrink curvature, EC2
        EStressA[i, 4] = Curveseff
        #   Total Curve, EC2
        EStressA[i, 5] = Curveseff + (Mome / 1000) / (Ief * Ec)
        #   Effective E
        #EStressA(i, 8) = abs(Ec * Ief / (Ig / 1000000000000#))
        EStressA[i, 7] = (NettMomC) / (Ig / 1000000000. * EStressA[i, 5])
        #Curvature based on strain in steel
        #EStressA(i, 11) = Curve1PS
                                                
        #Curvature based on strain in steel including tension stiffening
        if EStressA[i, 6] == 0:
            EStressA[i, 11] = EStressA[i, 5] + Curve1PS - EStressA[i, 2]
        else:
            EStressA[i, 11] = EStressA[i, 5] + Curve1PS - EStressA[i, 6]

    # EStressA(i, 12) = Curve1PS * EStressA(i, 11) 'Icr / Ief ' Curve1PS *
        return EStressA

def MCCurve(NettMom, NettAx, Ax, Mome, X, Strctens, strc, W, Depth, \
    AsComp, DTens, DComp, AsTens, Diatens, EComp, Cracked, Ig, \
    Sigstens, Ec, Es, MR, mSign, Mcr_Ec2, fct_EC2, k_t, Beta, \
    Strscomp, Strstens, CDepth, ANett, Epsstop, Epssbot, Epscs, Out = 1):
# Section curvature and crack width to fib Model Code
                                        
# Dim EStressA() As Double, K_1 As Double, K As Double, Dceff As Double, Aceff As Double, Ppeff As Double, Lsmax As Double
# Dim FctEff As Double, Epscm As Double, CWidth As Double, i As Long, Zeta As Double, NettMomC As Double
# Dim Curve1 As Double, Curve1PS As Double, Icr As Double, Ief As Double, Zt As Double, Zb As Double, CrackRatio As Double
# Dim Sg As Double, Xcr As Double, Sbase As Double, DCent As Double, Scr As Double, Curvesg As Double, Curvescr As Double, Curveseff As Double
                                        
    i = 0
    if Out == 0:
        EStressA = np.zeros((10, 1))
    else:
        EStressA = np.zeros((1, 11))
                                            
    if abs(NettMom) < Mcr_Ec2 and Cracked == False:  # And Out2 < 1:
        EStressA[i, 0] = 0
    else:
        K = 1#   # Code simplification
        K_1 = 1.8   # High bond bars
        # K_t = 0.6 for short term to 0.4 for long term; Note that MC 2010 uses Beta symbol for both crack width and curvature factors
                                        
                                        
        Dceff = (Depth - DTens) * 2.5
        if Dceff > (Depth - X) / 3: Dceff = (Depth - X) / 3
        Aceff = Dceff * W
                                        
        Ppeff = AsTens / Aceff
                                        
        Lsmax = K * (Depth - DTens - Diatens / 2) + 0.25 / K_1 * Diatens / Ppeff
       # CSpaceMax = 1.3 * (Depth - x)
       # if Lsmax > CSpaceMax: Lsmax = CSpaceMax
        FctEff = fct_EC2
                                            
        Epscm = (-Sigstens - (k_t * FctEff / Ppeff * (1 + MR * Ppeff))) / Es
        if Epscm < 0.6 * -Sigstens / Es: Epscm = 0.6 * -Sigstens / Es
        CWidth = 2 * Lsmax * Epscm
                                       
                                                
        if Out > 0:
            EStressA[i, 0] = CWidth
            EStressA[i, 1] = Lsmax * 2
        else:
            res = np.array([AsTens, Dceff, Aceff, Ppeff, k_t, -Sigstens, FctEff, Epscm, Lsmax * 2, CWidth])
            EStressA[0:10, 0] = res[:]
            return EStressA
                                            
    #Curvature without tension stiffening
    EStressA[i, 2] = (strc - Strctens) / (Depth) * mSign * 1000
    Icr = NettMom / (EStressA[i, 2] * Ec)
   # EStressA(i, 3) = (Strscomp - Strstens) / (Dtens - DComp) * mSign * 1000
                                        
    Zeta = 0
    NettMomC = NettMom - Ax * EComp
    if abs(NettMomC) > Mcr_Ec2 or Cracked == True:
        CrackRatio = abs(Mcr_Ec2 / NettMomC)
        if CrackRatio > 1: CrackRatio = 1
        Zeta = 1 - Beta * (CrackRatio) ** 2
        Curve1 = EStressA[i, 2]
        Curve1PS = (Strscomp - Strstens) / (DTens - DComp) * mSign * 1000
        Icr = (NettMomC / 1000) / (Curve1 * Ec) * mSign
        if Strscomp > 0 and Strstens > 0:
            Ief = Ig / 1000000000000.
        else:
            Ief = Icr / (1 - Beta * (1 - Icr / (Ig / 1000000000000.)) * CrackRatio ** 2)

        EStressA[i, 10] = 1 - Beta * CrackRatio ** 2 #Icr / Ief
    else:
        Zt = Ig / (CDepth - DComp)
        Zb = Ig / (CDepth - DTens)
                                        
        Strscomp = (NettAx * 1000 / ANett + (NettMom * 1000000 + NettAx * 1000 * (CDepth - Depth / 2)) / Zt) / Ec
        Strstens = (NettAx * 1000 / ANett + (NettMom * 1000000 + NettAx * 1000 * (CDepth - Depth / 2)) / Zb) / Ec
        Curve1 = (Strscomp - Strstens) / (DTens - DComp) * mSign * 1000
                                                
        #   Uncracked curvature; concrete strain
        EStressA[i, 6] = Curve1
        if Epsstop != 0 or Epssbot != 0:
            if mSign == 1:
                Strscomp = Strscomp - Epsstop
                Strstens = Strstens - Epssbot
            else:
                Strscomp = Strscomp - Epssbot
                Strstens = Strstens - Epsstop
        
        #Curvature based on strain in steel
        Curve1PS = (Strscomp - Strstens) / (DTens - DComp) * mSign * 1000
                                                
        if Strscomp > 0 and Strstens > 0:
            Ief = Ig / 1000000000000.
        else:
            Ief = (NettMomC / 1000) / (Curve1 * Ec)
    
        Icr = Ief
    
                                            
    #    MC curvature
    EStressA[i, 3] = (NettMomC / 1000) / (Ief * Ec)
                                        
    Sg = (AsTens * (DTens - Depth / 2) - AsComp * (Depth / 2 - DComp)) / 1000000000.
    if abs(NettMom) > Mcr_Ec2:
        Xcr = X
        if Xcr < 0: Xcr = 0
        Sbase = (Es / Ec) * (AsTens * (Depth - DTens) + AsComp * (Depth - DComp)) + W * Xcr * (Depth - Xcr / 2)
        DCent = Depth - Sbase / ((AsTens + AsComp) * (Es / Ec) + W * Xcr)
        Scr = (AsTens * (DTens - DCent) + AsComp * (DComp - DCent)) / 1000000000.
    else:
        Scr = Sg
                                        
    Curvesg = Epscs / 1000000. * Es / Ec * Sg / Ig
                                        
                                        
    Curvescr = Epscs / 1000000. * Es / Ec * Scr / Icr
    Curveseff = Zeta * Curvescr + (1 - Zeta) * Curvesg
                                            
    #   Shrink curvature, EC2
    EStressA[i, 4] = Curveseff
    #   Total Curve, EC2
    EStressA[i, 5] = Curveseff + (Mome / 1000) / (Ief * Ec)
    #   Effective E
    EStressA[i, 7] = abs(Ec * Ief / (Ig / 1000000000000.))
                                            
    #Curvature based on strain in steel
    EStressA[i, 8] = Curve1PS
                                            
    #Curvature based on strain in steel including tension stiffening
    if EStressA[i, 6] == 0:
        EStressA[i, 9] = EStressA[i, 5] + Curve1PS - EStressA[i, 2]
    else:
        EStressA[i, 9] = EStressA[i, 5] + Curve1PS - EStressA[i, 6]
    
    EStressA[i, 9] = Curve1PS * EStressA[i, 10] #Icr / Ief # Curve1PS *
    return EStressA

                                        
def GTCCurve(NettMom, NettAx, Ax, Mome, X, Strctens, strc, Depth, \
    DTens, DComp, AsTens, Diatens, EComp, Cracked, Ig, \
    Sigstens, Ec, Es, Phic, mSign, Mcr_Ec2, fct_EC2, EpsShrink, \
    Strscomp, Strstens, CDepth, BStar, Epsstop, Epssbot, Epscs, K_1 = 1, Out = 1):
# Section curvature and crack width to Gilbert Tension Chord Model
                                        
# Dim EStressA() As Double, K_2 As Double, K_3 As Double, Aceff As Double, CSpace As Double, ANett As Double
# Dim CWidth As Double, i As Long, Zeta As Double, Torb As Double, StrDiff As Double, CWMax As Double
# Dim Curve1 As Double, Curve1PS As Double, Icr As Double, Ief As Double, Zt As Double, Zb As Double, MR As Double
# Dim MRro As Double, MRroe As Double, Rotc As Double, SStar As Double, TorbLT As Double, StrDifflt As Double, CWidthlt As Double
# Dim Sg As Double, Xcr As Double, Sbase As Double, DCent As Double, Scr As Double, Curvesg As Double, Curvescr As Double, Curveseff As Double
# Dim Fstmax As Double, Fstmax1 As Double, Fstmax2 As Double, Fstmax3 As Double, SStar2 As Double, FstCrack As Double, MinavFst As Double
                                        
    i = 0
    if Out == -1:
        EStressA = np.zeros((27, 1))
    else:
        EStressA = np.zeros((6, 1))
                                            
    if abs(NettMom) < Mcr_Ec2 and Cracked == False:
        EStressA[0, 0] = 0
    else:
        MR = Es / Ec
        Aceff = 0.5 * (Depth - X) * BStar
        Rotc = AsTens / Aceff
        MRro = MR * AsTens / (DTens * BStar)
                                                
        # K_1 = 1#   # Code simplification
        K_2 = 1.667 + 0.00333 * Sigstens # High bond bars
        K_3 = (4.2 - Diatens / 10) * (1 - 20 * Rotc)
        if K_3 < 1.5: K_3 = 1.5
        Torb = K_1 * K_2 * K_3 * fct_EC2
                                        
        CSpace = fct_EC2 * Diatens / (2 * Torb * Rotc)
        SStar = CSpace * 2 / 3
        if CSpace > Depth * 2:
            CSpace = Depth * 2
            if SStar > Depth * 2: SStar = Depth * 2
        
        StrDiff = -Sigstens - Torb * CSpace / Diatens * (1 + MRro)
        CWidth = StrDiff / Es * CSpace
                                                
        
        TorbLT = Torb * 0.7
        MRroe = MR * Rotc * (1 + Phic)
        StrDifflt = -Sigstens - TorbLT * SStar / Diatens * (1 + MRroe) + EpsShrink * Es
      #  if StrDifflt > -Sigstens: StrDifflt = -Sigstens
        CWidthlt = StrDifflt / Es * SStar
        CWMax = 0.3
        #Torblt = 0.7 * Torb = 0.7 * K_1 * K_3 * fct_ec2 * (1.667+.00333*fstmax)
        #SStar = 2/3 * fct_ec2 * DiaTens / (2 * Torb * Rotc)
        #Torblt * SStar =  0.7 * 2/3 * fct_ec2 * DiaTens / (2 * Rotc)
        Fstmax1 = CWMax * Es / SStar + 0.7 * fct_EC2 / (3 * Rotc) * (1 + MRroe) - EpsShrink * Es
        # Interpolate to find Fstmax
        SStar2 = SStar * (1.667 + 0.00333 * Sigstens) / (1.667 - 0.00333 * Fstmax1)
        Fstmax2 = CWMax * Es / SStar2 + 0.7 * fct_EC2 / (3 * Rotc) * (1 + MRroe) - EpsShrink * Es
        Fstmax = Fstmax1 + (Fstmax2 - Fstmax1) * (-Fstmax1 - Sigstens) / (Fstmax2 - Sigstens - Fstmax1 * 2)
                                                
        if Out >= 0:
        #Col 1 Long Term, Col 2 Short Term
            EStressA[0, 0] = CWidthlt
            # EStressA[0, 1] = CWidth
            EStressA[1, 0] = SStar
            # EStressA[1, 1] = CSpace
            EStressA[2, 0] = Fstmax
            if Out == 0:
                return EStressA
            else:
                if Out < 3:
                    return EStressA[Out-1, 0]
                else:
                    return np.array([''])
        
        else:
            res = np.array([AsTens, MRro, X, Aceff, Rotc, -Sigstens, K_1, K_2, K_3, Torb, CSpace, StrDiff, CWidth, SStar, TorbLT, MRroe, Fstmax, CWidthlt, Fstmax1, Fstmax2,SStar2, StrDifflt])
            EStressA[0:22, 0] = res[:]
            
                                            
    #Curvature without tension stiffening
    EStressA[22, 0] = (strc - Strctens) / (Depth) * mSign
    #Icr = NettMom / (EStressA(i, 3) * Ec)
                                        
    if abs(NettMom) > Mcr_Ec2 or Cracked == True:
        # Find average stress in reinforcement = max steel stress - Torb*crack spacing/db
        FstCrack = fct_EC2 * Es / Ec
        if -Sigstens < FstCrack:
            EStressA[23, 0] = -Sigstens - Torb * CSpace / Diatens
            # Check that min. steel stress > steel stress at cracking
        else:
            EStressA[23, 0] = -Sigstens - (Torb * CSpace / Diatens * (FstCrack + (-Sigstens - FstCrack) / 2)) / -Sigstens
        
        MinavFst = (-Sigstens + FstCrack) / 2
        if EStressA[23, 0] < MinavFst: EStressA[23, 0] = MinavFst
        EStressA[24, 0] = EStressA[23, 0] / Es / (DTens - X)
                                        
                                                
    else:
        Zt = Ig / (CDepth - DComp)
        Zb = Ig / (CDepth - DTens)
        ANett = W * Depth
        Strscomp = (NettAx * 1000 / ANett + (NettMom * 1000000 + NettAx * 1000 * (CDepth - Depth / 2)) / Zt) / Ec
        Strstens = (NettAx * 1000 / ANett + (NettMom * 1000000 + NettAx * 1000 * (CDepth - Depth / 2)) / Zb) / Ec
        Curve1 = (Strscomp - Strstens) / (DTens - DComp) * mSign
                                                
        #   Uncracked curvature; concrete strain
        EStressA[24, 0] = Curve1
#        if Epsstop <> 0 Or Epssbot <> 0:
#            if mSign = 1:
#                Strscomp = Strscomp - Epsstop
#                Strstens = Strstens - Epssbot
#            else:
#                Strscomp = Strscomp - Epssbot
#                Strstens = Strstens - Epsstop
#            End if
#        End if
#        #Curvature based on strain in steel
#        Curve1PS = (Strscomp - Strstens) / (DTens - DComp) * mSign * 1000
#
#        if Strscomp > 0 And Strstens > 0:
#            Ief = Ig / 1000000000000#
#        else:
#            Ief = (NettMomC / 1000) / (Curve1 * Ec)
#        End if
#        Icr = Ief
#        #    Curvature
#        EStressA(i, 4) = (Mome / 1000) / (Ief * Ec)
    return EStressA

                                            
                                        
#     Sg = (AsTens * (DTens - Depth / 2) - AsComp * (Depth / 2 - DComp)) / 1000000000#
#     if abs(NettMom) > Mcr_Ec2:
#         Xcr = X
#         if Xcr < 0: Xcr = 0
#         Sbase = (Es / Ec) * (AsTens * (Depth - DTens) + AsComp * (Depth - DComp)) + W * Xcr * (Depth - Xcr / 2)
#         DCent = Depth - Sbase / ((AsTens + AsComp) * (Es / Ec) + W * Xcr)
#         Scr = (AsTens * (DTens - DCent) + AsComp * (DComp - DCent)) / 1000000000#
#     else:
#         Scr = Sg
#     End if
                                        
#     Curvesg = Epscs / 1000000# * Es / Ec * Sg / Ig
                                        
                                        
#     Curvescr = Epscs / 1000000# * Es / Ec * Scr / Icr
#     Curveseff = Zeta * Curvescr + (1 - Zeta) * Curvesg
                                            
#     #   Shrink curvature, EC2
#     EStressA(i, 5) = Curveseff
#     #   Total Curve, EC2
#     EStressA(i, 6) = Curveseff + (Mome / 1000) / (Ief * Ec)
#     #   Effective E
#     EStressA(i, 8) = abs(Ec * Ief / (Ig / 1000000000000#))
                                            
#     #Curvature based on strain in steel
#     EStressA(i, 9) = Curve1PS
                                            
#     #Curvature based on strain in steel including tension stiffening
#     if EStressA(i, 7) = 0:
#         EStressA(i, 10) = EStressA(i, 6) + Curve1PS - EStressA(i, 3)
#     else:
#         EStressA(i, 10) = EStressA(i, 6) + Curve1PS - EStressA(i, 7)
#     End if
#    EStressA(i, 10) = Curve1PS * EStressA(i, 11) #Icr / Ief # Curve1PS *
#     GTCCurve = EStressA
# End Function
                                        
def CTCCurve(NettMom, NettAx, Ax, Mome, X, Strctens, strc, Depth, W, \
    DTens, DComp, AsTens, Diatens, EComp, Cracked, Ig, \
    Sigstens, Ec, Es, mSign, Mcr_Ec2, fct_EC2, EpsShrink, \
    Strscomp, Strstens, Yoe, Epsstop, Epssbot, Epscs, Out = 1):
# Section curvature and crack width to Castel Tension Chord Model
                                        
# Dim EStressA() As Double, K_1 As Double, K_2 As Double, K_3 As Double, Aceff As Double, CSpace As Double
# Dim CWidth As Double, i As Long, Torb As Double, StrDiff As Double
# Dim MR As Double, d_1 As Double, d_2 As Double
# Dim Rotc As Double, Epsst As Double
# Dim Znc As Double, Zc As Double, Etcmax As Double
                                        
                                        
    i = 0
    if Out == 0:
        EStressA = np.zeros((18, 1))
    else:
        EStressA = np.zeros((2, 1))
                                            
    if abs(NettMom) < Mcr_Ec2 and Cracked == False:
        EStressA[i, 0] = 0
    else:
        MR = Es / Ec
        d_1 = DTens - Yoe - Diatens / 2
        d_2 = Depth - DTens - Diatens / 2
        Aceff = W * ((d_1) / 2 + Diatens + (d_2) * (1 - (d_2) / (2 * (d_1)))) - AsTens
        Epsst = Strstens
        Znc = DTens - Yoe / 3
        Zc = DTens - X / 3
        Etcmax = 0.9 * -Epsst / (Znc / Zc * (1 + Aceff / (AsTens * Es / Ec)))
        if Etcmax > fct_EC2 / Ec: Etcmax = fct_EC2 / Ec
        StrDiff = -Sigstens - fct_EC2 * Aceff / AsTens * 2 / 3
                                                
        Rotc = AsTens / (0.5 * (Depth - X) * W)
        #MRro = MR * AsTens / (Depth * BStar)
        K_1 = 1#   # Code simplification
        K_2 = 1.667 + 0.00333 * Sigstens # High bond bars
        K_3 = (4.2 - Diatens / 10) * (1 - 20 * Rotc)
        if K_3 < 1.5: K_3 = 1.5
        Torb = K_1 * K_2 * K_3 * fct_EC2
                                        
        CSpace = fct_EC2 * Diatens / (2 * Torb * Rotc)
        if CSpace > Depth * 2: CSpace = Depth * 2
                                                
        CWidth = StrDiff / Es * CSpace
                                                
        if Out > 0:
            EStressA[0, 0] = CWidth
            EStressA[1, 0] = CSpace
        else:
            res = np.array([AsTens, Yoe, DTens, Diatens, Aceff, -Sigstens, X, Znc, Zc, Znc/Zc, Etcmax, StrDiff, CSpace, CWidth])
            EStressA[0:14,0] = res[:]
           
    return EStressA


@xl_func
@xl_arg('Curvein', 'numpy_column<var>')
@xl_arg('Axin', 'numpy_column')
@xl_arg('Momin', 'numpy_column')
@xl_arg('Out1', 'int')
@xl_arg('Beta', 'float')
@xl_arg('Strainin', 'numpy_column')
@xl_arg('Prestress', 'numpy_column')
@xl_arg('Cracked', 'numpy_column')
@xl_return('numpy_array')                                        
def py_PLCurve(Curvein, Axin, Momin, Out1, Beta, Strainin = [], Prestress= [], Cracked = []):
# ' Section curvature including tension stiffening to EC2 and the effect of shrinkage using effective negative prestress
                                        
    code = 3    # Eurocode 2
                                        
    if type(Prestress) != np.ndarray:
        Prestress = np.zeros(2)
        PSA = np.zeros(2)
    
    W = Curvein[0]
    Depth = Curvein[1]
    DiaBot = Curvein[5]
    NumBot = Curvein[6]
    CovBot = Curvein[7]
    DiaTop = Curvein[2]
    NumTop = Curvein[3]
    CovTop = Curvein[4]
    Fc = Curvein[8]
                                        
    Es = Curvein[10]
    Ec = Curvein[11]
    Fct = Curvein[12]
    Epscs = Curvein[13]
    Ig = ((Depth / 1000)** 3 * (W / 1000)) / 12
    Ect_ = Ec
    if type(Strainin) == np.ndarray:
        T0 = Strainin[0]
        T = Strainin[1]
        Shrinkin = np.zeros(5)
        if T >= T0 + 0.01:
            H0 = Strainin[2]
            RH = Strainin[3]
                                        
            Shrinkin[0] = Fc
            Shrinkin[2] = H0
            Shrinkin[3] = RH
            Shrinkin[4] = Strainin[4]
                                        
            AgingCoeffA = AgingC(Fc, H0, RH, T0, T, code, 1)
            Phi = AgingCoeffA[0, 3]
            Chi = AgingCoeffA[0, 4]
            Ectj = AgingCoeffA[0, 5] * 1000
            Ect_ = AgingCoeffA[0, 6] * 1000
    
    Curvein[11] = Ect_
                                        
    NumRows = Axin.shape[0]
                                        
    Curveouta = np.zeros(NumRows)
                                        
    for i in range(0, NumRows):
        Ax = np.array([Axin[i]])
        Mome = np.array([Momin[i]])
        Out2 = 4
                                        
        CurveA = py_EStress(Curvein, Ax, Mome, 8, 4, Prestress, 3, CrackedA = Cracked)
        if Mome < 0: CurveA[0, 0] = -CurveA[0, 0]
        Curve1 = CurveA[0, 0]
        PS2A = np.zeros(2)
        if type(Strainin) == np.ndarray and T >= T0 + 0.01: Epscs = Shrink(Shrinkin, T, 1, code)
        PS2A[0] = PSA[0] - Epscs / 1000000 * Es
        PS2A[1] = PSA[1] - Epscs / 1000000 * Es
        Curvein[13] = 0
                                        
        if PS2A[0] != 0 or PS2A[1] != 0:
                                        
            CurveA = py_EStress(Curvein, Ax, Mome, 8, 4, Prestress, 3, CrackedA = Cracked)
            Curve1a = CurveA[0, 0]
                                        
            CurveA = py_EStress(Curvein, Ax, Mome, 8, 4, PS2A, 3, CrackedA = Cracked)
            Curve2 = CurveA[0, 0]
        else:
            Curve1a = Curve1
            Curve2 = Curve1

                                        
        if Out1 == 1:
            Curveouta[i] = Curve1
        elif Out1 == 2:
            Curveouta[i] = Curve2 - Curve1a
        elif Out1 == 3:
            Curveouta[i] = Curve1 + (Curve2 - Curve1a)
        elif Out1 == 4:
            Curveouta[i] = abs(Mome[0] / (Curve1 * Ig))
        elif Out1 == 5:
            Curveouta[i] = abs(Mome[0] / (Curve2 * Ig))                                        
        else: 
            Curveouta[i] = np.nan

    return Curveouta

@xl_func
@xl_arg('EStressin', 'numpy_column<var>')
@xl_arg('TStiffin', 'numpy_column')
@xl_arg('Axin', 'numpy_column')
@xl_arg('Momin', 'numpy_column')
@xl_arg('Prestress', 'numpy_column')
@xl_arg('Cracked', 'numpy_column')
@xl_return('numpy_column')  
def py_TStiff(EStressin, TStiffin, Axin, Momin, Prestress = [], Cracked= []):
# ' Section curvature including concrete tensile stress

    Tol = 0.0001
    Maxit = 100
                                        

    if type(Cracked) != np.ndarray: Cracked = False
    PStressA = np.zeros(2)
    if type(Prestress) == np.ndarray:
        PStressA[0] = Prestress[0]
        PStressA[1] = Prestress[1]
                                        
    Width = EStressin[0]
    Depth = EStressin[1]
    HDepth = Depth / 2

    EStressResA = py_EStress(EStressin, Axin, Momin, 9, 0, PStressA)
                                                                            
    TopStrain = EStressResA[0, 0]
    DNA = EStressResA[0, 3]
    Fct = EStressResA[0, 4]
    mSign = EStressResA[0, 5]
    Ig = EStressResA[0, 6]
    Curve1 = EStressResA[0, 7]
    BotStrain = EStressResA[0, 8]
    Mcr = EStressResA[0, 9]
    MinX = EStressResA[0, 10]
    MaxX = Depth
                                        
    Ec = EStressin[11]
    Alpha1 = TStiffin[0]
    Epstu = TStiffin[1] / 1000000
    if TStiffin.shape[0] > 3:
        SBlock = TStiffin[2]
        Epsco = TStiffin[3] / 1000000
    else:
        SBlock = 1
    
    if SBlock == 1: Epsco = Fct / Ec
    fdct = Fct * Alpha1
                                            
                                        
    
    if mSign == 1:
        Diac = EStressin[2]
        Numc = EStressin[3]
        CovC = EStressin[4]
        Diat = EStressin[5]
        Numt = EStressin[6]
        Covt = EStressin[7]
    else:
        Diac = EStressin[5]
        Numc = EStressin[6]
        CovC = EStressin[7]
        Diat = EStressin[2]
        Numt = EStressin[3]
        Covt = EStressin[4]
                                        
    Asc = (Diac / 2)** 2 * np.pi * Numc
    Dsc = CovC + Diac / 2
                                        
    Ast = (Diat / 2)** 2 * np.pi * Numt
    Dst = Depth - Covt - Diat / 2
    Es = EStressin[10]
                                        
    Pdiff = 1000
    MDiff = 1000
    Iter = 0
    Fctens = 0
    Mctens = 0
                                        
    if abs(Momin) > Mcr:
        while (Pdiff > Tol or MDiff > Tol) and Iter < Maxit:
            Axin2 = Axin - Fctens
            Momin2 = Momin - Mctens
                                        
            Iter = Iter + 1
            # Find force and moment due to concrete tension
            Dct1 = DNA * (1 + Epsco / TopStrain)
            if SBlock == 1:
                Sigct1 = Fct
                Sigct2 = fdct
            else:
                Sigct1 = Fct * Alpha1
                Sigct2 = Sigct1
                if Dct1 > Depth:
                    Sigct1 = Sigct1 * ((Depth - DNA) / (Dct1 - DNA))** 2
                    Dct1 = Depth
        
            if Dct1 < Depth:
                Dct2 = DNA * (1 + Epstu / TopStrain)                                  
                Sigct3 = 0
                if Dct2 > Depth:
                    Sigct3 = Sigct2 * (1 - (Depth - Dct1) / (Dct2 - Dct1))
                    Dct2 = Depth
            else:
                Fctens2 = 0
                Fctens3 = 0
                Mctens2 = 0
                Mctens3 = 0
                                        
            if SBlock == 1:
                Fctens1 = -Width * Sigct1 / 2 * (Dct1 - DNA) / 1000
            else:
                Fctens1 = -Width * Sigct1 * 2 / 3 * (Dct1 - DNA) / 1000
            
            if Dct1 < Depth:
                Fctens2 = -Width * Sigct2 / 2 * (Dct2 - Dct1) / 1000
                Fctens3 = 0
                if Sigct3 != 0: Fctens3 = -Width * Sigct3 / 2 * (Dct2 - Dct1) / 1000
            
            Fctens = Fctens1 + Fctens2 + Fctens3                            
                                        
            if SBlock == 1:
                Mctens1 = (Fctens1 * (HDepth - (DNA + (Dct1 - DNA) * 2 / 3)) / 1000) * mSign
            else:
                Mctens1 = (Fctens1 * (HDepth - (DNA + (Dct1 - DNA) * 3 / 5)) / 1000) * mSign
            
            if Dct1 < Depth:
                Mctens2 = (Fctens2 * (HDepth - (Dct1 + (Dct2 - Dct1) / 3)) / 1000) * mSign
                Mctens3 = 0
                if Fctens3 != 0: Mctens3 = (Fctens3 * (HDepth - (Dct1 + (Dct2 - Dct1) * 2 / 3)) / 1000) * mSign
            
            Mctens = Mctens1 + Mctens2 + Mctens3
                                        
            Pdiff = abs(Axin2[0] + Fctens - Axin[0])
            MDiff = abs(Momin2 + Mctens - Momin)
            if Pdiff > 0: 
                MaxX = DNA 
            else: 
                MinX = DNA
                                        
                                        
            Axin2 = Axin - Fctens
            Momin2 = Momin - Mctens                            
                                        
            EStressResA = py_EStress(EStressin, Axin2, Momin2, 9, 0, PStressA, 3, CrackedA =Cracked)
                                                    
            TopStrain = EStressResA[0, 0]
            DNA = EStressResA[0, 3]

            Fct = EStressResA[0, 4]
                                                    
            Curve2 = EStressResA[0, 7]
            Cracked = True
                                        
    else:
        Curve1 = EStressResA[0, 7]
        Curve2 = (Momin / 1000 + Axin / 1000 * (DNA - Depth / 2) / 1000) / (Ec * Ig / 1000000000000)

                                        
    if Iter >= Maxit: return np.array(["Did not converge"])

    TStiffa = np.zeros(8)                      
    TStiffa[0] = Curve2
    TStiffa[1] = Curve1
    TStiffa[2] = DNA
    TStiffa[3] = TopStrain
                                        
    TStiffa[4] = Fctens
    TStiffa[5] = Mctens
    TStiffa[6] = Pdiff
    TStiffa[7] = Iter
                                            
                                            
    return TStiffa

def AgingC(Fck, H0, RH, T0, T, Code = 3, Out = 1):

    DSigma = np.zeros(54)
    Ti = np.zeros(55)
    CreepData = np.zeros(5)

    if Out == 0:
        ResA = np.zeros((55, 7))
    else:
        ResA = np.zeros((1, 7))
    

    if Code == 3:
        Ec = EC2Props(Fck, 28, 3)[0]
        Ect0 = EC2Props(Fck, T0, 13)[0]
        CreepData[0] = Fck
        CreepData[1] = T0
        CreepData[2] = H0
        CreepData[3] = RH
        CreepData[4] = 0
    elif Code == 6:
        Ec = 21500 * ((Fck + 8) / 10) ** (1/3)
        BetaEto = (exp(0.25 * (1 - (28 / T0) ** 0.5))) ** 0.5
        Ect0 = Ec * BetaEto
    else:
        return "Incorrect Code"
    

    # ' Create table of 53 time steps from T0 to T
    Ti[0] = T0
    Ti[1] = T0
    Ti[2] = Ti[0] + 0.01
    Q = 10 ** 0.125  #' exp((log(T) - log(T0 + 0.01)) / 52)
    
    for k in range(3, 55):
        Ti[k] = (Ti[k - 1] - Ti[1]) * Q + Ti[1]    #' Ti(k - 1) * q
        if (Ti[k] > T): Ti[k] = T
    
    if Out == 0: ResA[54, 1] = Ti[54]
    # ' Find stress change from T0 to T(i)
    DSigma[0] = Ect0
    ResA[0, 0] = Ect0
    ResA[0, 5] = Ect0
    for i in range(1, 54):
        TiHalf = Ti[i + 1]
        Csum = 0
        for j in range(0, i - 1):
            Tj = (Ti[j] + Ti[j + 1]) / 2
            if Code == 3:
                Ectj = EC2Props(Fck, Tj, 13)[0]
                Phi = Creep(CreepData, TiHalf - Tj,1, Code, Tj) * Ect0 / Ec
            else:
                Ectj = Ec * (exp(0.25 * (1 - (28 / Tj) ** 0.5))) ** 0.5
                Phi = PhiCoef(Fck, H0, RH, Tj, TiHalf, Code)

            if Out == 0: ResA[i, 5] = Ectj

            Csum = Csum + DSigma[j] * (1 + Phi) / Ectj

        Tii = (Ti[i] + Ti[i + 1]) / 2
        if Code == 3:
            Ecti = EC2Props(Fck, Tii, 13)[0]
            Phi = Creep(CreepData, TiHalf - Tii, 1, Code, Tii) * Ect0 / Ec
        else:
            Ecti = Ec * (exp(0.25 * (1 - (28/Tii) ** 0.5))) ** 0.5
            Phi = PhiCoef(Fck, H0, RH, Tii, TiHalf, Code)

        DSigma[i] = (Ecti / (1 + Phi)) * (1 - Csum)
        if Out == 0: ResA[i, 0] = DSigma[i]
    
    if Out == 1:
        ResA[0, 0] = DSigma[i - 1]
        ResA[0, 5] = Ectj

    # ' Find relaxation function
    for i in range(0, 54):
        TiHalf = Ti[i + 1]
        Csum = 0
        for j in range(0, i):
            Csum = Csum + DSigma[j]

        RThalf = Csum
        if RThalf < 0: RThalf = 0
        if Code == 3:
            Phi = Creep(CreepData, TiHalf - T0, 1, Code, T0) * Ect0 / Ec
        else:
            Phi = PhiCoef(Fck, H0, RH, T0, TiHalf, Code)

        if i == 0:
            Chi = 0
        else:
            if Ti[i] == Ti[i + 1]:
                break
            Chi = (1 / (1 - RThalf / Ect0)) - 1 / Phi

        R = RThalf / Ect0
        if Out == 0:
            ResA[i, 1] = TiHalf
            ResA[i, 2] = RThalf
            ResA[i, 3] = Phi
            ResA[i, 4] = Chi
            ResA[i, 6] = Ect0 / (1 + Phi * Chi)
            if RThalf == 0:
                for k in range(i + 1, 54):
                    TiHalf = Ti[k+1]
                    ResA[k, 1] = TiHalf
                    ResA[k, 2] = 0
                    Phi = Creep(CreepData, TiHalf - T0, 1, Code, T0) * Ect0 / Ec
                    ResA[k, 3] = Phi
                    ResA[k, 4] = Chi
                break
            
    if Out != 0:
        ResA[0, 1] = TiHalf
        ResA[0, 2] = RThalf
        ResA[0, 3] = Phi
        ResA[0, 4] = Chi
        ResA[0, 6] = Ect0 / (1 + Phi * Chi)

    Phi = PhiCoef(Fck, H0, RH, T0, T, Code)

    return ResA

def PhiCoef(Fck, H0, RH, T1, T2, Code = 1) :

    Fcm = Fck + 8
    Bfcm = 5.3 / ((Fcm / 10) ** 0.5)
    PhiRH = 1 + (1 - (RH / 100)) / (0.46 * ((H0 / 100) ** (1 / 3)))
    Betat0 = 1 / (0.1 + T1 ** 0.2)
    Phi0 = PhiRH * Bfcm * Betat0
    Betah = 1.5 * (1 + (0.012 * RH) ** 18) * H0 + 250
    if Betah > 1500: Betah = 1500

    BetaC = ((T2 - T1) / (Betah + T2 - T1)) ** 0.3
    PhiCEB = Phi0 * BetaC
    S = 0.25

    if Code == 3:
        return PhiCEB
    else:
        Betacc = exp(S * (1 - (28 / T1) ** 0.5))
        Betae = Betacc ** 0.5
        return PhiCEB * Betae


@xl_func  
@xl_arg('ShrinkData', 'numpy_column')
@xl_arg('AgeDays', 'float')
@xl_arg('Out1', 'int')                                      
def Shrink(ShrinkData, AgeDays, Out1 = 1, code = 1):
# ' Shrinkage to AS 3600, AS 5100, EC 2, or MC2010
    ResA = np.zeros(6)                                                          
    if code == 1:
        Fc = ShrinkData[0]
        HypThick = ShrinkData[2]
        RH = ShrinkData[3]
        BaseShrink = ShrinkData[4]
        if BaseShrink == 0: BaseShrink = 800
        if Fc > 50:
            AFShrink = (0.08 * Fc - 1) * 50
        else:
            AFShrink = (0.07 * Fc - 0.5) * 50
    
        AShrink = AFShrink * (1 - exp(-AgeDays * 0.07))
        
        BDShrink = (0.9 - 0.005 * Fc) * BaseShrink
        Alpha1 = 0.8 + 1.2 * exp(-HypThick * 0.005)
        K_1 = Alpha1 * AgeDays** 0.8 / (AgeDays** 0.8 + 0.15 * HypThick)
        DShrink = K_1 * RH * BDShrink
        TShrink = AShrink + DShrink

    elif code == 2:
        Fc = ShrinkData[0]
        HypThick = ShrinkData[2]
        RH = ShrinkData[3]
        BaseShrink = ShrinkData[4]
                                        
        AFShrink = (0.06 * Fc - 1) * 50
        AShrink = AFShrink * (1 - exp(-AgeDays / 10))
        BDShrink = (1 - 0.008 * Fc) * BaseShrink
        Alpha1 = 0.8 + 1.2 * exp(-HypThick * 0.005)
        K_1 = Alpha1 * AgeDays** 0.8 / (AgeDays** 0.8 + 0.15 * HypThick)
        DShrink = K_1 * RH * BDShrink
        TShrink = AShrink + DShrink
                                        
    elif code == 3:
        Fc = ShrinkData[0]
        Fcm = Fc + 8
        TotalDays = AgeDays + ShrinkData[1]
        HypThick = ShrinkData[2]
        RH = ShrinkData[3]
        Alpha = ShrinkData[4]
                                        
        RH = RH / 100
        BetaRH = 1.55 * (1 - RH** 3)
        Alphads1 = Alpha + 4
        if Alpha == 1: Alphads1 = Alphads1 + 1
        Alphads2 = 0.12 - Alpha / 10
        BDShrink = 0.85 * ((220 + 110 * Alphads1) * exp(-Alphads2 * Fcm / 10)) * BetaRH
        Kh = 0.7
        if HypThick < 500: Kh = Kh + (500 - HypThick) * 0.00025
        if HypThick < 300: Kh = Kh + (300 - HypThick) * 0.00075
        if HypThick < 200: Kh = Kh + (200 - HypThick) * 0.0005
        if Kh > 1: Kh = 1
        Betads = AgeDays / (AgeDays + 0.04 * (HypThick** 3)** 0.5)
        DShrink = BDShrink * Kh * Betads
        AFShrink = 2.5 * (Fc - 10)
        AShrink = (1 - exp(-0.2 * TotalDays** 0.5)) * AFShrink
        TShrink = AShrink + DShrink
                                        
    elif code == 6:
        Fc = ShrinkData[0]
        Fcm = Fc + 8
        TotalDays = AgeDays + ShrinkData[1]
        HypThick = ShrinkData[2]
        RH = ShrinkData[3]
        Alphabs = ShrinkData[4]
        Alphads1 = ShrinkData[5]
        Alphads2 = ShrinkData[6]
                                        
        RH = RH / 100
        BetaS1 = (35 / Fcm)** 0.1
        if BetaS1 > 1: BetaS1 = 1
        if RH < (BetaS1 * 99):
            BetaRH = 1.55 * (1 - RH** 3)
        else:
            BetaRH = 0.25
        
        BDShrink = ((220 + 110 * Alphads1) * exp(-Alphads2 * Fcm))
# '        Kh = 0.7
# '        if HypThick < 500: Kh = Kh + (500 - HypThick) * 0.00025
# '        if HypThick < 300: Kh = Kh + (300 - HypThick) * 0.00075
# '        if HypThick < 200: Kh = Kh + (200 - HypThick) * 0.0005
# '        if Kh > 1: Kh = 1
        Betads = (AgeDays / (AgeDays + 0.035 * (HypThick** 2)))** 0.5
        DShrink = BDShrink * BetaRH * Betads
        AFShrink = 2.5 * (Fc - 10)
        BetaBs = 1 - exp(-0.2 * TotalDays)
        AShrink = Alphabs * (0.1 * Fcm / (6 + 0.1 * Fcm))** 2.5 * BetaBs
        TShrink = AShrink + DShrink
    else:
        return "Invalid Code"
                                        
    ResA[0] = TShrink
    ResA[1] = AFShrink
    ResA[2] = AShrink
    ResA[3] = BDShrink
    ResA[4] = DShrink
    if code == 1: ResA[5] = K_1
                                        
    if Out1 == 0:
        return ResA
    else:
        return ResA[Out1-1]

@xl_func  
@xl_arg('CreepData', 'numpy_column')
@xl_arg('LoadDays', 'float')
@xl_arg('Out1', 'int')
@xl_arg('AgeatLoad', 'float')                                                                       
def Creep(CreepData, LoadDays, Out1 = 1, code = 1, AgeatLoad =0., LoadTemp = 20., Sig0 = 0.):
# ' Creep strain to AS 3600 (Code 1), AS 5100 (Code 2), EC 2 (Code 3), or MC2010 (Code 6)

    ResA = np.zeros(2)                                    
    Fcm = CreepData[0] + 8
    if AgeatLoad == 0:
        DaysLoad = CreepData[1]
    else:
        DaysLoad = AgeatLoad
    
    HypThick = CreepData[2]
    RH = CreepData[3]
    if code == 3: Alpha = CreepData[4]
    # ' LoadDays = AgeDays - DaysLoad
                                        
    if code == 1:
        BCreep = BaseCreep(Fcm)
                                        
        Alpha2 = 1 + 1.12 * exp(-HypThick * 0.008)
        K_2 = Alpha2 * LoadDays** 0.8 / (LoadDays** 0.8 + 0.15 * HypThick)
                                        
        # 'if DaysLoad > 28: MinDays = 28 else: MinDays = DaysLoad
        # 'if DaysLoad > 28: MaxDays = DaysLoad - 28 else: MaxDays = 0
        if DaysLoad < 1: DaysLoad = 1
        K_3 = 2.7 / (1 + np.log10(DaysLoad) / np.log10(10))
        # 'if K_3 < 0.9: K_3 = 0.9
        if Fcm <= 50:
            K_5 = 1
        else:
            Alpha3 = 0.7 / (RH * Alpha2)
            K_5 = (2 - Alpha3) - 0.02 * (1 - Alpha3) * Fcm
        
        if Sig0 <= 0.45 * Fcm:
            K_6 = 1#
        else:
            K_6 = exp(1.5 * (Sig0 / Fcm - 0.45))
    
        BCreep = BCreep * K_3 * RH * K_5 * K_6
        TCreep = K_2 * BCreep
    
    elif code == 2:
        BCreep = BaseCreep(Fcm)
                                        
        Alpha2 = 1 + 1.12 * exp(-HypThick * 0.008)
        K_2 = Alpha2 * LoadDays** 0.8 / (LoadDays** 0.8 + 0.15 * HypThick)
                                        
        if DaysLoad > 28: 
            MinDays = 28 
        else: 
            MinDays = DaysLoad
        if DaysLoad > 28: 
            MaxDays = DaysLoad - 28 
        else: 
            MaxDays = 0
        K_3 = 1.75 - 0.65 * (MinDays - 7) / 21 - MaxDays * (0.2 / 337)
        if K_3 < 0.9: K_3 = 0.9
        Alpha3 = 0.7 / (RH * Alpha2)
        if Fcm <= 50: 
            K_5 = 1 
        else: 
            K_5 = (2 - Alpha3) - 0.02 * (1 - Alpha3) * Fcm
        BCreep = BCreep * K_3 * RH * K_5
        TCreep = K_2 * BCreep
                                        
    elif code == 3:  # EC2
        RH = RH / 100
        Alpha1 = (35 / Fcm)** 0.7
        Alpha2 = (35 / Fcm)** 0.2
        Alpha3 = (35 / Fcm)** 0.5
                                        
        if Fcm <= 35:
            PhiRH = 1 + (1 - RH) / (0.1 * HypThick** (1 / 3))
        else:
            PhiRH = (1 + (1 - RH) / (0.1 * HypThick** (1 / 3)) * Alpha1) * Alpha2
        
                                        
        Betafcm = 16.8 / Fcm** 0.5
        Betat0 = 1 / (0.1 + DaysLoad** 0.2)
        if Fcm <= 35:
            Betah = 1.5 * (1 + (1.2 * RH)** 18) * HypThick + 250
        else:
            Betah = 1.5 * (1 + (1.2 * RH)** 18) * HypThick + 250 * Alpha3
        
        if Betah > 1500: Betah = 1500
                                        
        BetaC = (LoadDays / (Betah + LoadDays))** 0.3
                                        
        BCreep = PhiRH * Betafcm * Betat0
        TCreep = BCreep * BetaC
                                        
    elif code == 6:  # FIB Model Code 2010
        RH = RH / 100
        Betacfcm = 1.8 / (Fcm** 0.7)
        Betact = log((30 / DaysLoad + 0.035)** 2 * LoadDays + 1)
        Betadfcm = 412 / (Fcm** 1.4)
        BetaRH = (1 - RH) / ((0.1 * HypThick / 100)** (1 / 3))
        Betadt0 = 1 / (0.1 + DaysLoad** 0.2)
        Alphafcm = (35 / Fcm)** 0.5
        Betah = 1.5 * HypThick + 250 * Alphafcm
        if Betah > 1500 * Alphafcm: Betah = 1500 * Betafcm
        GammaT = 1 / (2.3 + (3.5 / (DaysLoad** 0.5)))
        
        if LoadTemp > 20:
            Betah = Betah * exp(1500 / (273 + LoadTemp) - 5.12)
            Phit = exp(0.015 * (LoadTemp - 20))
        else:
            Phit = 1
        
        Betadt = (LoadDays / (Betah + LoadDays))** GammaT * Phit
        Bdcreep = Betadfcm * BetaRH * Betadt0 * Phit** 1.2
        
                
        BCreep = Betacfcm + Bdcreep
        TCreep = Betact * Betacfcm + Bdcreep * Betadt
        
    
    else:
        return "Invalid Code"
    
                                                             
    ResA[0] = TCreep
    ResA[1] = BCreep
                                        
                                        
    if Out1 == 0:
        return ResA
    elif Out1 < 3:
        return ResA[Out1-1]
    else:
        return  np.array([Betact, Betacfcm, Bdcreep, Betadt])
    

@xl_func
@xl_arg('Out', 'int')
# @xl_return('numpy_column')
def py_EC2Props(Fck, AgeDays, Out = 0, CType = 0):
    # Dim Fcm As Double, fctm As Double, Ecm As Double, Epsc1 As Double, Epscu1 As Double
    # Dim Epsc2 As Double, Epscu2 As Double, n As Double, Epsc3 As Double, Epscu3 As Double, Fcm_t As Double, Fctm_t As Double, Ecm_t As Double
    # Dim S As Double, Betacc As Double, ResA(1 To 13, 1 To 1) As Double, ResTexta(1 To 13, 1 To 1) As String

    Fcm, fctm, Ecm, Epsc1, Epscu1, Epsc2, Epscu2, n, Epsc3, Epscu3, Fcm_t, Fctm_t, Ecm_t = np.zeros(13)                
    
    if Out >= 0:
        Fcm = Fck + 8
                                        
        if Fck <= 50:
            fctm = 0.3 * Fck ** (2 / 3)
        else:
            fctm = 2.12 * log(1 + (Fcm / 10))
             
                                        
        if Out == 0 or Out == 3 or Out == 13:
            Ecm = 22 * (Fcm / 10) ** 0.3
                                        
        if Out == 0 or Out == 4:
            Epsc1 = 0.7 * Fcm ** 0.31
            if Epsc1 > 2.8: Epsc1 = 2.8
            Epsc1 = Epsc1/1000
                                        
        if Out == 0 or Out == 5:
            if Fck <= 50:
                Epscu1 = 3.5
            else:
                Epscu1 = 2.8 + 27 * ((98 - Fcm) / 100) ** 4
                if Epscu1 < 2.8: Epscu1 = 2.8
            Epscu1 = Epscu1/1000
                                        
        if Out == 0 or Out == 6:
            if Fck <= 50:
                Epsc2 = 2
            else:
                Epsc2 = 2. + 0.085 * (Fck - 50) ** 0.53
            Epsc2 = Epsc2/1000 * 0.999
                                        
        if Out == 0 or Out == 7:
            if Fck <= 50:
                Epscu2 = 3.5
            else:
                Epscu2 = 2.6 + 35 * ((90 - Fck) / 100) ** 4
            Epscu2 = Epscu2/1000
            if Epsc2 > Epscu2: Epsc2 = Epscu2
                                        
        if Out == 0 or Out == 8:
            if Fck <= 50:
                n = 2.
            else:
                n = 1.4 + 23.4 * ((90 - Fck) / 100) ** 4
                                        
        if Out == 0 or Out == 9:
            if Fck <= 50:
                Epsc3 = 1.75
            else:
                Epsc3 = 1.75 + 0.55 * ((Fck - 50) / 40)
            Epsc3 = Epsc3/1000
                                        
        if Out == 0 or Out == 10:
            if Fck <= 50:
                Epscu3 = 3.5
            else:
                Epscu3 = 2.6 + 35 * ((90 - Fck) / 100) ** 4
            Epscu3 = Epscu3/1000

                                        
        if Out == 0 or Out == 11 or Out == 12 or Out == 13:
                                        
            if CType == 0: 
                S = 0.25
            elif CType == -1: 
                S = 0.38
            elif CType == 1: 
                S = 0.2
            else:
                return "Invalid ctype"

            Betacc = exp(S * (1 - (28 / AgeDays) ** (1 / 2)))
                                        
            Fcm_t = Betacc * Fcm
                                        
            Fctm_t = Betacc * fctm
                                        
            if AgeDays >= 28: Fctm_t = Betacc ** (2 / 3) * fctm
                                        
            Ecm_t = (Fcm_t / Fcm) ** 0.3 * Ecm
                                        
        if Out < 0 or Out > 13:
            return "Invalid Out index"
                                  
    if Out == -1:
        ResTexta = np.array(["Fcm", "fctm", "Ecm", "Epsc1", "Epscu1", "Epsc2", "Epscu2", "n", "Epsc3", "Epscu3", "Fcm_t", "Fctm_t", "Ecm_t"])
        return ResTexta
                                        
    else:
       ResA = np.array([Fcm, fctm, Ecm, Epsc1, Epscu1, Epsc2, Epscu2, n, Epsc3, Epscu3, Fcm_t, Fctm_t, Ecm_t])                                     
    
    if Out == 0:
        return ResA
    else:
    
        return ResA[Out-1]

@xl_func
@xl_arg('ConcA', 'numpy_array<float>')
@xl_arg('Reo', 'numpy_array<float>')
@xl_arg('Loads', 'numpy_array<float>')
@xl_arg('UnitA', 'numpy_array<var>')
@xl_arg('CodeRange', 'numpy_array<var>', ndim = 1)
@xl_arg('Defaults', 'numpy_array', ndim = 1)
def py_FindNAAng(ConcA, Reo, Loads, UnitA, CodeRange = '', Defaults = ''):

    # ForceUnitA = np.zeros((1,2))
    # StressUnitA = np.zeros((1,2))
    # MomUnitA = np.zeros((1,2))
    # LunitA = np.zeros((1,2))
    # FactA = ConvertUnits(UnitA, ForceUnitA, StressUnitA, MomUnitA, LunitA, ConcA, Reo, Loads)
    # FactA = ConvertUnits(UnitA, ConcA, Reo, Loads)
    # UnitA[0,0] = 1

    # NumArgs = 4

    # if type(CodeRange) == np.ndarray:
    #     NumArgs = NumArgs + 1

    # ConcRows = ConcA.shape[0]
    # ReoRows = Reo.shape[0]
    # Coeff = np.zeros((ConcRows + ReoRows + 2, 9))
    ActAng = atan2(-Loads[0, 2], Loads[0, 1]) * 180 / np.pi
    # Coeff[0, 0] = ActAng
    # Coeff[0, 1] = ConcRows
    # Coeff[0, 2] = ReoRows
    Func = "call_UMomResAng"
    fun = globals()[Func]
    Ak = ActAng - 89.
    Bk = ActAng + 89.

    # args = np.array([[ActAng], ConcA, Reo, Loads, UnitA, CodeRange])
    args = [[ActAng], ConcA, Reo, Loads, UnitA, CodeRange]
    Res = sopt.brentq(fun, Ak, Bk, args)
    if Res < -90. : Res = Res + 180.
    return Res  #[0,0]


def call_UMomResAng(NAAng, args):
    ActAng = args[0][0]
    ConcA = np.copy(args[1])
    Reo = np.copy(args[2])
    Loads = np.copy(args[3]) 
    UnitA = np.copy(args[4])
    CodeRange = np.copy(args[5])
    res = py_UMomResAng(NAAng, ActAng, ConcA, Reo, Loads, UnitA, CodeRange)
    return res

@xl_func
@xl_arg('kwargs', 'dict<str, var>')
def xlcall_UMomResAng(NAAng, kwargs):
    kwargs = get_kwargs_int_range(kwargs, False)
    ActAng = kwargs['ActAng']
    ConcA = kwargs['ConcA']
    Reo = kwargs['Reo']
    ReoRows = Reo.shape[0]
    if Reo[0, 7] == None: Reo[0, 7] = 0.
    for i in range(1, ReoRows):
        if Reo[i, 6] == None: Reo[i, 6] = Reo[i-1, 6]
        if Reo[i, 7] == None: Reo[i, 7] = 0. 
        if Reo[i, 8] == None: Reo[i, 8] = Reo[i-1, 8]
    Loads = kwargs['Loads']
    UnitA = kwargs['UnitA']
    CodeRange = np.array(kwargs['CodeRange'], dtype = np.float64)
    res = py_UMomResAng(NAAng, ActAng, ConcA, Reo, Loads, UnitA, CodeRange)
    return res

@xl_func
@xl_arg('kwargs', 'dict<str, var>')
def call_UMomBiax(NAAng, kwargs):
    kwargs = get_kwargs_int_range(kwargs, False)
    ConcA = kwargs['ConcA']
    Reo = np.array(kwargs['Reo'], dtype = np.float64)
    Loads = kwargs['Loads']
    UnitA = kwargs['UnitA']
    CodeRange = np.array(kwargs['CodeRange'], dtype = np.float64)
    Loads[0, 3] = NAAng    
    res = py_UmomBiax(ConcA, Reo, Loads,  CodeRange, UnitA, 2, 8)
    return res

@xl_func
@xl_arg('ActAng', 'float')
@xl_arg('NAAng', 'float')
@xl_arg('ConcA', 'numpy_array<float>')
@xl_arg('Reo', 'numpy_array<float>')
@xl_arg('Loads', 'numpy_array<float>')
@xl_arg('CodeRange', 'numpy_array<var>', ndim = 1)
@xl_arg('UnitA', 'numpy_array<var>')
@xl_arg('Out_Index', 'int')
def py_UMomResAng(NAAng, ActAng, ConcA, Reo, Loads, UnitA, CodeRange, Out_Index = 0):
# Dim ActAng As Double
# Dim ConcRows As Long, ReoRows As Long, i As Long, j As Long, k As Long, Res As Variant, AngDiff As Double
# Dim ConcA As Variant, Reo As Variant, Loads As Variant, Units As Variant, CodeRange As Variant

    Loads[0, 3] = NAAng

    if Out_Index == 1: 
        Res = py_UmomBiax(ConcA, Reo, Loads,  CodeRange, UnitA, 2, NAAng = NAAng)
        return Res[:, 0]
        
    Res = py_UmomBiax(ConcA, Reo, Loads,  CodeRange, UnitA, 2, 8)
    
    try:
        AngDiff = Res[0, 0] - ActAng
    except:
        return Res
    if AngDiff < -180: AngDiff = AngDiff + 360
    if AngDiff > 180: AngDiff = AngDiff - 360
    return AngDiff

@xl_macro
def py_SetNAAng():
    xl = xl_app()
    calcang = xl.Range("CalcNA").Value
    xl.Range("NAAng").Value = calcang
    return 0

@xl_func
@xl_arg('EStressin', 'numpy_column<var>')
@xl_arg('Axin', 'numpy_column')
@xl_arg('Momin', 'numpy_column')
@xl_arg('SectionA', 'numpy_array', ndim = 2)
@xl_arg('Code', 'int')
def py_CrackWidth(EStressin, SectionA, Axin, Momin, code= 1):
    #  Return crack width and crack spacing for a section with one or more variables with an array of values.
    numsect = SectionA.shape[0]
    numax = Axin.shape[0]
    nummom = Momin.shape[0]
    numvar = SectionA.shape[1]
    varoff = SectionA[0,:]
    ResA = np.zeros((numsect, 2))
    # Ax = Axin[0]
    # Mom = Momin[0]
    res = py_EStress(EStressin, Axin, Momin, 8, 0, code= code)
    ResA[0, :] = res[0:2, 0]
    if numsect > 2:
        for i in range(1,numsect):
            for j in range(numvar):
                row = int(varoff[j])
                EStressin[row] = SectionA[i, j]
            res = py_EStress(EStressin, Axin, Momin, 8, 0, code= code)
            ResA[i, :] = res[0:2, 0]
    return ResA

@xl_func
@xl_arg('CodeA', 'numpy_array<var>', ndim = 1)
@xl_return('numpy_column<var>')
def py_CodeName(CodeA, Fcu = 0.):
# Dim DefaultA(1 To 6, 1 To 1) As String, SBlockType As Variant, Epscu As Variant, CNum As Long
    # Application.Volatile
    CNum = CodeA[0]
    DefaultA = np.zeros(7, dtype = object)
    if CNum == 0: CNum = 1
    if CNum == 1:
        DefaultA[0] = "AS3600"
        DefaultA[1] = "Default = " + str(ASPhit1)
        if CodeA[4] is None : CodeA[4] = 0.
        if CodeA[4] < 0.25:
            DefaultA[2] = "Default = " + str(ASPhic)
        else:
            DefaultA[2] = "Default = 0.65"
    
        DefaultA[3] = "Default = " + str(ASEpscu)
        DefaultA[4] = "Default = 0"

    elif CNum == 2:
        DefaultA[0] = "AS5100"
        DefaultA[1] = "Default = " + str(ASPhit2)
        DefaultA[2] = "Default = " + str(ASPhic)
        DefaultA[3] = "Default = " + str(ASEpscu)

    elif CNum == 3:
        SBlockType = CodeA[5]
        if SBlockType == None: SBlockType = 2
        if SBlockType > 1:
            Epscu, Epsc2 = ECFact(Fcu, 0)[0:2]
        else:
            Epscu, Epsc2 = ECFact(Fcu, 0)[5:]
        DefaultA[0] = "EC 2"
        DefaultA[1] = "Default = " + str(ECPhit)
        DefaultA[2] = "Default = " + str(ECPhic)
        DefaultA[3] = "Default = " + str(Epscu)

    elif CNum == 7:
        DefaultA[0] = "ACI318_08"
        DefaultA[1] = "Default = " + str(ACIPhit)
        DefaultA[2] = "Default = " + str(ACIPhic)
        DefaultA[3] = "Default = " + str(ACIEpscu)
    else:
        DefaultA[0] = "Not yet implemented"
    
    if CNum == 3:
        
        if SBlockType == 0:
            DefaultA[5] = "Rectangular"
        elif SBlockType == 1:
            DefaultA[5] = "Linear-Rectangular"
        else:
            DefaultA[5] = "Parabolic-Rectangular (default)"
        if SBlockType == 0:
            DefaultA[6] = ''
        else:
            DefaultA[6] = "Default = " + str(Epsc2)

    
    else:
        DefaultA[5] = ''
        DefaultA[6] = ''
    
    return DefaultA


def ECFact(Fcu, RFfcu):
# Dim PropsA As Variant, RtnA(1 To 4) As Double
    RtnA = np.zeros(7)
    if Fcu > 50:
        if Fcu < 90: 
           RFfcu = RFfcu * (1 - (Fcu - 50) / 200) 
        else:
            RFfcu = RFfcu * 0.8

    Rfcu = Fcu * RFfcu

    PropsA = EC2Props(Fcu, 28)
    RtnA[0] = PropsA[6] / 1000    # Epscu2
    RtnA[1] = PropsA[5] / 1000    # Epsc2
    RtnA[5] = PropsA[9] / 1000    # Epscu3
    RtnA[6] = PropsA[8] / 1000    # Epsc3
    if Fcu <= 50:
        G = 0.8
    else:
        if Fcu < 90:
            G = 0.8 - (Fcu - 50) / 400
        else:
            G = 0.7
    
    RtnA[2] = G
    RtnA[3] = Rfcu
    RtnA[4] = PropsA[5]
    return RtnA


def NAXY(ConcTrim, NAangr, CCentXY):
    n = int((ConcTrim[0,1]+1)/2)
    coorda = np.zeros((n*2,2))
    y = ConcTrim[0,0]
    for i in range(0, n*2, 2):
        coorda[i,1] = y
        coorda[i, 0] = ConcTrim[0, i+2]
        coorda[i+1,1] = y
        coorda[i+1, 0] = ConcTrim[0, i+3]
    coorda = RotateC(coorda, NAangr, CCentXY, 3)
    return coorda

@xl_func
@xl_arg('Strains', 'numpy_array', ndim=1)
@xl_return('numpy_column')
def StressBlock(Strains, Code, BlockType,Fc):
    # Plot stress vs strain for AS3600 and EC2
    rows = Strains.shape[0]
    resA = np.zeros(rows)
    match Code:
        case 1:
            SBdat = SBFact3600(Fc, BlockType)
            G, Fc, Epsmax = SBdat[[1, 2, 3]]
            if BlockType < 3:
                for i in range(0, rows):
                    strain = Strains[i]
                    if strain >= Epsmax*(1-G): 
                        if strain <= Epsmax: resA[i] = Fc
            else:
                Eps0, k = SBdat[[4,6]]
                for i in range(0, rows):
                    strain = Strains[i]
                    if strain >= Eps0: 
                        if strain <= Epsmax: resA[i] = Fc
                    else:
                        nu = strain/Eps0
                        resA[i] = Fc*((nu*(k-nu))/(1+(k-2)*nu))
        case 3:
            SBdat = SBFact(Fc, BlockType)
            Eps0, Fc, Epsmax = SBdat[[1, 4, 0]]
            if BlockType == 0:
                for i in range(0, rows):
                    strain = Strains[i]
                    if strain >= Eps0: 
                        if strain <= Epsmax: resA[i] = Fc
            else:
                n = SBdat[2]
                for i in range(0, rows):
                    strain = Strains[i]
                    if strain >= Eps0: 
                        if strain <= Epsmax: resA[i] = Fc
                    else:
                        nu = strain/Eps0
                        if BlockType == 1:
                            resA[i] = Fc*nu
                        else:
                            resA[i] = Fc*(1-(1-nu)**n)
                
    return resA 

@xl_func
def EquivStressBlock(fc, Code, version):
    # Find rectangular stress block parameters exactly equivalent to code parabolic linear stress block.
    # Currently only AS3600 draft 2026.
    if Code == 1 and version == 3:
        SBA = SBFact3600(fc, 3)
        alpha3, G, k = SBA[[0, 1, 6]]
        D = 1-G
        forcefunc = '(x/D*(k-x/D))/(1+(k-2)*x/D)'
        momfunc = 'x*(x/D*(k-x/D))/(1+(k-2)*x/D)'
        pforce = py_QuadS(forcefunc, [0, D], ['D', 'k'], [D, k])[0,0]
        pmom = py_QuadS(momfunc, [0, D], ['D', 'k'], [D, k])[0,0]
        tforce = pforce + G
        tmom = pmom + G*(1-G/2)
        LA = tmom/tforce
        Gamma = (1-LA)*2
        alpha2 = alpha3*tforce/Gamma
        return alpha2, Gamma 