##-------------------------------------------------------------------------------
# Name:         pyNumPy
# Purpose:      Call Numpy functions from  Excel
#
# Author:      Doug Jenkins
#
# Created:     12/05/2026
# Copyright:   (c) Interactive Design Services Pty Ltd 2022-2026
# Licence:     GNU General Public Licence
#-------------------------------------------------------------------------------


# from __future__ import division
# from multiprocessing.forkserver import read_signed
# from os import RTLD_NODELETE
import numpy  as np
import numpy.polynomial.polynomial as poly
# import numpy.random.Generator as gen
import numpy.linalg as la 
import operator as op

import time
import math 
from math import gcd
# from numba import double, jit, njit  

from pyxll import xl_func, xl_arg, xl_return, get_type_converter
from pyxll import xl_menu, get_active_object, xl_app, xl_macro
import win32com.client
import win32api


def tuple2list(x):
    x = list(x)
    for i in range(0,len(x)):
        x[i] = list(x[i])
    return x

def list2dict(x):
    """
    Return a list as a dictionary
    """
    y = dict()
    i = 0
    for val in x:
        y[i] = val
        i += 1
    return y 

@xl_func
@xl_arg('x', 'object')
def py_DType(x):
    return str(type(x))


##@xl_arg("x", np.array)
#@xl_func
#@xl_arg("x", np.array, ndim= 2)
#@xl_arg("y", np.array, ndim= 2)
#@xl_ret(expand='table')
def MatrixMult(x, y):
    return x.dot(y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/random/generated/numpy.random.randn")
@xl_arg("r", "int")
@xl_arg("c", "int")
@xl_return('numpy_array', ndim=2)
def py_RandArray(r, c):
    return np.random.randn(r, c)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/random/generated/numpy.random.randint")
@xl_arg("Low", "int")
@xl_arg("High", "int")
@xl_arg("r", "int")
@xl_arg("c", "int")
@xl_return('numpy_array', ndim=2)
def py_RandIntA(Low, High, r, c = 1):
    return np.random.randint(Low, High, [r, c])

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/random/generated/numpy.random.uniform")
@xl_arg("Low")
@xl_arg("High")
@xl_arg("r", "int")
@xl_arg("c", "int")
@xl_return('numpy_array', ndim=2)
def py_RandUniformA(Low, High, r, c = 1):
    return np.random.uniform(Low, High, [r, c])


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.polynomial.polynomial.polyroots")
@xl_arg("coeff", "numpy_array", ndim= 1)
@xl_return('numpy_array', ndim=2)  
def py_PolyRoots(coeff, axis = 0):
    """
    Find the real and complex roots of a polynomial equation, calling the Numpy polyroots function.
    coeff: Row or column of function coefficients; must be listed in order of increasing powers of x
    axis: Optional, axis for return of complex values, default = 0
    """
    rtna = poly.polyroots(coeff)
    if type(rtna[0]) == np.float64:
        return np.array([rtna])
    else:
        return py_Complex2FloatA(rtna, axis)

@xl_func( category="py-Maths", help_topic="http://docs.scipy.org/doc/numpy/reference/routines.polynomials.polynomial")
@xl_arg("coeff", "numpy_array", ndim= 1)
@xl_return('numpy_array', ndim=2) 
def py_PolyRoots2(coeff):
    """
    Find the real and complex roots of a polynomial equation, calling the Numpy Polynomial function and .roots method.
    coeff: Row or column of function coefficients; must be listed in order of increasing powers of x
    """
    Pol = poly.Polynomial(coeff)
    rtna = Pol.roots()
    if type(rtna[0]) == np.float64:
        return np.array([rtna])
    else:
        return np.array([rtna.real, rtna.imag])

@xl_func("numpy_array<ndim=1> CoeffA, bool Inc_power, bool Row_out: numpy_array", category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.polynomial.polynomial.polyroots")
def py_Polyroots0(CoeffA, Inc_power, Row_out):
    """
    Find the real and complex roots of a polynomial equation: a x^n + b x^(n-1) ... + y x + z = 0
    CoeffA: Row or column of function coefficients
    Inc_power: Optional, default False = coefficents listed in order of descending powers of x
    Row_out: Optional, default False = roots output in two columns (real and imaginary parts of each root)
    """
# Create output array; two columns x (number of roots + 1)
    nroots = CoeffA.shape[0]-1
    resa = np.zeros((nroots+1,2))
# polyroots requires an array with coefficients listed in ascending powers of x
# If Inc_power is False reverse the order of the coefficients
    if Inc_power == False:
        res = poly.polyroots(CoeffA[::-1])
    else:
        res = poly.polyroots(CoeffA[:])
# Convert complex results to a pair of floats, and count the number of complex roots
    numi = 0
    for i in range(0,nroots):
        resa[i,0] = res[i].real
        resa[i,1] = res[i].imag
        if resa[i,1] != 0: numi = numi+1
# Write the number of real and complex roots to the end of resa
    i = i+1
    resa[i,0] = nroots-numi
    resa[i,1] = numi
# Return the results as a row or column, depending on the value of Row_out
    if Row_out == False :
        return resa
    return np.transpose(resa)

@xl_func("numpy_array CoeffA, bool Inc_power, bool Row_out: numpy_array", category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.polynomial.polynomial.polyroots")
def py_PolyrootsC(CoeffA, Inc_power = False, Row_out = False):
    """
    Find the real and complex roots of a polynomial equation: a x^n + b x^(n-1) ... + y x + z = 0
    CoeffA: Row or column of function coefficients
    Inc_power: Optional, default False = coefficents listed in order of descending powers of x
    Row_out: Optional, default False = roots output in two columns (real and imaginary parts of each root)
    """

    if CoeffA.shape[0] < CoeffA.shape[1]: CoeffA = CoeffA.T
    nroots = CoeffA.shape[0]

    if CoeffA.shape[1] > 1 :
        croots = np.zeros((nroots), dtype=complex)
        for i in range(0,nroots):
            croots[i] = complex(CoeffA[i,0], CoeffA[i,1])
        return py_Polyroots0(croots, Inc_power, Row_out)
    else:
        CoeffA = CoeffA[:,0]
        return py_Polyroots0(CoeffA, Inc_power, Row_out)



@xl_func 
@xl_arg("CoeffA", "numpy_array", ndim= 1)
@xl_arg("Inc_power", 'bool')
@xl_arg("Row_out", 'bool')
@xl_return('numpy_array', ndim=2) 
#  @njit
def py_Quadratic(CoeffA, Inc_power = False, Row_out = False):
    """
    Find the real and complex roots of a quadratic equation: a x^2 + b x + c = 0
    CoeffA: Row or column of function coefficients
    Inc_power: Optional, default False = coefficents listed in order of descending powers of x
    Row_out: Optional, default False = roots output in two columns (real and imaginary parts of each root)
    """
    if Inc_power:
        C, B1, A = CoeffA[0:3]
    else:
        A, B1, C = CoeffA[0:3]
    QuadA = np.zeros((3,2), dtype = np.float64)
    
    if (A == 0.):
        NR = 1
        SR = 0.
        if (B1 != 0.): SR = -C / B1
        LR = 0
        SI = 0
        LI = 0
    elif (C == 0):
        NR = 2
        SR = 0
        LR = -B1 / A
        SI = 0
        LI = 0
    
    else:
        # Compute discriminant avoiding overflow
        B = B1 / 2
        if (abs(B) >= abs(C)):
            E = 1. - (A / B) * (C / B)
            D = math.sqrt(abs(E)) * abs(B)
        else:
            E = A
            if (C < 0): E = -A
            E = B * (B / abs(C)) - E
            D = math.sqrt(abs(E)) * math.sqrt(abs(C))
        
        if E >= 0:
            # Real zeros
            NR = 2
            if (B >= 0): D = -D
            LR = (-B + D) / A
            SR = 0
            if (LR != 0): SR = (C / LR) / A
            SI = 0
            LI = 0
        else:
            # complex conjugate zeros
            SR = -B / A
            LR = SR
            SI = abs(D / A)
            LI = -SI

    if NR == 1:
        QuadA[0, 0] = SR
        QuadA[2, 0] = NR
    else:
        if LR < SR:
            QuadA[0, 0] = LR
            QuadA[1, 0] = SR
            QuadA[2, 0] = NR
            if NR == 0:
                QuadA[0, 1] = LI
                QuadA[1, 1] = SI
                QuadA[2, 1] = 2
        else:
            QuadA[0, 0] = SR
            QuadA[1, 0] = LR
            QuadA[2, 0] = NR
            if NR == 0:
                QuadA[0, 1] = SI
                QuadA[1, 1] = LI
                QuadA[2, 1] = 2

# Return the results as a row or column, depending on the value of Row_out
    if Row_out == False :
        return QuadA
    return np.transpose(QuadA)

@xl_func 
@xl_arg("coeff", "numpy_array", ndim= 1)
@xl_arg("Inc_power", 'bool')
@xl_arg("Row_out", 'bool')
@xl_return('numpy_array', ndim=2) 
#  @njit
def py_CubicT(coeff, Inc_power = False, Row_out = False):
    if Inc_power:
        d, c, b, a = coeff[0:4]
    else:
        a, b, c, d = coeff[0:4]
    p = (3 * a * c - b**2) / (3 * a**2)
    q = (2 * b**3 - 9 * a * b * c + 27 * a**2 * d) / (27 * a**3)
    
    resa = np.zeros((4,1))
    if p == 0 or q == 0:
        if p == 0:
            t = (-q)**(1/3)
        else:
            t = abs(p)**0.5
            if p < 0: t = -t
        resa[0,0] = t-b/(3*a)
        resa[3,0] = 1
        return resa 
    
    NReal = 1
    if p<0 :
        if 4 * p**3 + 27 * q**2 < 0: NReal = 3

    resa[3,0] = NReal
    twoRtmpO3 = 2 * (abs(p) / 3)**0.5
    bO3a = b / (3 * a)

    if NReal == 3:
    #  Trigonometric solution for 3 reaal roots
        ThirdACos3Op = (math.acos(3 * q / (2 * p) * (-3 / p)**0.5)) / 3
        TwoThirdPi = math.pi * 2 / 3
        
        resa[0,0] = twoRtmpO3 * math.cos(ThirdACos3Op) - bO3a
        resa[1,0] = twoRtmpO3 * math.cos(ThirdACos3Op - TwoThirdPi) - bO3a
        resa[2,0] = twoRtmpO3 * math.cos(ThirdACos3Op - 2 * TwoThirdPi) - bO3a
        
    elif p < 0:
    #  Hyperbolic solution 1 for 1 real root
        resa[0,0] = -twoRtmpO3 * abs(q) / q * math.cosh(math.acosh(-3 * abs(q) / (2 * p) * (-3 / p)**0.5) / 3) - bO3a
    else:
    #  Hyperbolic solution 2 for 1 real root
        resa[0,0] = -twoRtmpO3 * math.sinh((math.asinh(3 * q / (2 * p) * (3 / p)**0.5)) / 3) - bO3a
    
    # Return the results as a row or column, depending on the value of Row_out
    if Row_out == False :
        return resa
    return np.transpose(resa)
    

@xl_func 
@xl_arg("coeff", "numpy_array", ndim= 1)
@xl_arg("Inc_power", 'bool')
@xl_arg("Row_out", 'bool')
@xl_return('numpy_array', ndim=2) 
#  @njit
def py_Cubic(coeff, Inc_power = False, Row_out = False):
    """
    Find the real roots of a cubic equation: a x^3 + b x^2 + c x + d = 0
    CoeffA: Row or column of function coefficients
    Inc_power: Optional, default False = coefficents listed in order of descending powers of x
    Row_out: Optional, default False = roots output in one column (each real root)
    """
    if Inc_power:
        C, B, A, Z = coeff[0:4]
    else:
        Z, A, B, C = coeff[0:4]

    CubicA = np.zeros((4,1))
    if Z != 1.0:
        A = A / Z
        B = B / Z
        C = C / Z

    q = (A * A - 3 * B)
    R = (2 * A * A * A - 9 * A * B + 27 * C)

    Q_ = q / 9
    R_ = R / 54

    Q3 = Q_ * Q_ * Q_
    R2 = R_ * R_

    CR2 = 729 * R * R
    CQ3 = 2916 * q * q * q

    if (R_ == 0 and Q_ == 0):
        CubicA[3, 0] = 3

        CubicA[0, 0] = -A / 3
        CubicA[1, 0] = -A / 3
        CubicA[2, 0] = -A / 3

    elif (CR2 == CQ3):
        CubicA[3, 0] = 3
        sqrtQ = (Q_)**0.5

        if (R > 0):
            CubicA[0, 0]= -2 * sqrtQ - A / 3
            CubicA[1, 0] = sqrtQ - A / 3
            CubicA[2, 0] = sqrtQ - A / 3
        else:
            CubicA[0, 0] = -sqrtQ - A / 3
            CubicA[1, 0] = -sqrtQ - A / 3
            CubicA[2, 0] = 2 * sqrtQ - A / 3
        
    elif (R2 < Q3):
        CubicA[3, 0] = 3
        sgnR = -1
        if R >= 0: sgnR = 1
        Ratio = sgnR * (R2 / Q3)**0.5
        Theta = math.acos(Ratio)
        Norm = -2 * (Q_)**0.5

        CubicA[0, 0] = Norm * math.cos(Theta / 3) - A / 3
        CubicA[1, 0] = Norm * math.cos((Theta - 2. * math.pi) / 3) - A / 3
        CubicA[2, 0] = Norm * math.cos((Theta + 2. * math.pi) / 3) - A / 3

    else:
        CubicA[3, 0] = 1
        sgnR = -1
        if R_ >= 0: sgnR = 1 
        A_ = -sgnR * (abs(R_) + (R2 - Q3)**0.5)**(1 / 3)
        B_ = Q_ / A_
        CubicA[0, 0] = A_ + B_ - A / 3
        CubicA[1, 0] = 0
        CubicA[2, 0] = 0

    # Return the results as a row or column, depending on the value of Row_out
    if Row_out == False :
        return CubicA
    return np.transpose(CubicA)


@xl_func(category="py-Maths", help_topic="https://newtonexcelbach.com/2014/01/14/solving-quadratic-cubic-quartic-and-higher-order-equations-examples")
@xl_arg("coeff", "numpy_array", ndim= 1)
@xl_arg("Inc_power", 'bool')
@xl_arg("Row_out", 'bool')
@xl_return('numpy_array', ndim=2) 
#  @njit
def py_CubicC(coeff, Inc_power = False, Row_out = False):
    """
    Find the real and complex roots of a cubic equation: a x^3 + b x^2 + c x + d = 0
    CoeffA: Row or column of function coefficients
    Inc_power: Optional, default False = coefficents listed in order of descending powers of x
    Row_out: Optional, default False = roots output in two columns (real and imaginary parts of each root)
    """
    if Inc_power:
        C, B, A, Z = coeff[0:4]
    else:
        Z, A, B, C = coeff[0:4]
    CubicA = np.zeros((4,2), dtype = np.float64)
    if Z != 1.0:
        A = A / Z
        B = B / Z
        C = C / Z

    q = (A * A - 3 * B)
    R = (2 * A * A * A - 9 * A * B + 27 * C)

    Q_ = q / 9
    R_ = R / 54

    Q3 = Q_ * Q_ * Q_
    R2 = R_ * R_

    CR2 = 729 * R * R
    CQ3 = 2916 * q * q * q

    if (R_ == 0 and Q_ == 0):
        CubicA[3, 0] = 3

        CubicA[0, 0] = -A / 3
        CubicA[1, 0] = -A / 3
        CubicA[2, 0] = -A / 3

    elif (CR2 == CQ3):
        CubicA[3, 0] = 3
        sqrtQ = (Q_)**0.5

        if (R > 0):
            CubicA[0, 0]= -2 * sqrtQ - A / 3
            CubicA[1, 0] = sqrtQ - A / 3
            CubicA[2, 0] = sqrtQ - A / 3
        else:
            CubicA[0, 0] = -sqrtQ - A / 3
            CubicA[1, 0] = -sqrtQ - A / 3
            CubicA[2, 0] = 2 * sqrtQ - A / 3
        
    elif (R2 < Q3):
        CubicA[3, 0] = 3
        sgnR = -1
        if R >= 0: sgnR = 1
        Ratio = sgnR * (R2 / Q3)**0.5
        Theta = math.acos(Ratio)
        Norm = -2 * (Q_)**0.5

        CubicA[0, 0] = Norm * math.cos(Theta / 3) - A / 3
        CubicA[1, 0] = Norm * math.cos((Theta - 2. * math.pi) / 3) - A / 3
        CubicA[2, 0] = Norm * math.cos((Theta + 2. * math.pi) / 3) - A / 3

        # ' Sort CubicA into increasing order
        # BubbleSort CubicA, 1, 3math.c

    else:
        CubicA[3, 0] = 1
        sgnR = -1
        if R_ >= 0: sgnR = 1 
        A_ = -sgnR * (abs(R_) + (R2 - Q3)**0.5)**(1 / 3)
        B_ = Q_ / A_

        if (A_+ B_ < 0):
            CubicA[0, 0] = A_ + B_ - A / 3
            CubicA[1, 0] = -0.5 * (A_ + B_) - A / 3
            CubicA[1, 1] = -((3.0)**0.5 / 2.0) * abs(A_ - B_)
            CubicA[2, 0] = -0.5 * (A_ + B_) - A / 3
            CubicA[2, 1] = ((3.0)**0.5 / 2.0) * abs(A_ - B_)
        else:
            CubicA[0, 0] = A_ + B_ - A / 3
            CubicA[1, 0] = -0.5 * (A_ + B_) - A / 3
            CubicA[1, 1] = -((3.0)**0.5 / 2.0) * abs(A_ - B_)
            CubicA[2, 0] = -0.5 * (A_ + B_) - A / 3
            CubicA[2, 1] = ((3.0)**0.5 / 2.0) * abs(A_ - B_)

        CubicA[3, 0] = 1
        CubicA[3, 1] = 2

    # Return the results as a row or column, depending on the value of Row_out
    if Row_out == False :
        return CubicA
    return np.transpose(CubicA)


@xl_func 
@xl_arg("coeff", "numpy_array", ndim= 1)
@xl_arg("Inc_power", 'bool')
@xl_arg("Row_out", 'bool')
@xl_return('numpy_array', ndim=2) 
#  @njit
def py_Quartic(coeff, Inc_power = False, Row_out = False, CheckError = True):
    """
    Find the real and complex roots of a quartic equation: a x^4 + b x^3 + c x62 + d X + e = 0
    CoeffA: Row or column of function coefficients
    Inc_power: Optional, default False = coefficents listed in order of descending powers of x
    Row_out: Optional, default False = roots output in two columns (real and imaginary parts of each root)
    CheckError: Optional, default True = return maximum error values
    """
    ZeroVal = 1e-15
    if Inc_power:
        E, D, C, B, A = coeff[0:5]
    else:
        A, B, C, D, E= coeff[0:5]
    sol = np.zeros((6,2))

    if A == 0:
        coeffc = coeff[1:5]
        CubicA = py_CubicC(coeffc)
        sol[0:3,:] = CubicA[0:3,:]
        sol[4,:] = CubicA[3,:]
        return sol

    p = (-3 * B**2 + 8 * A * C) / (8 * A**2)
    q = (B**3 - 4 * A * B * C + 8 * D * A**2) / (8 * A**3)
    R = (-3 * B**4 + 16 * A * B**2 * C - 64 * A**2 * B * D + 256 * A**3 * E) / (256 * A**4)

    # Solve cubic resolvent
    CA = np.zeros(4)
    CA[0] = 8
    CA[1] = -4 * p
    CA[2] = -8 * R
    CA[3] = 4 * p * R - q**2

    Z = py_CubicC(CA)
    ncube = int(Z[3, 0])

    zsol = -1E+99
    for i in range(0, ncube):
        if Z[i, 0] > zsol: zsol = Z[i, 0]

    Z[0, 0] = zsol
    # Check for one real root < 0
    if ncube == 1 and zsol <= ZeroVal and (Z[1, 1] >= 0 or abs(q / 10000000) < ZeroVal):
        Z[0, 0] = -Z[0, 0] / 2
        Z[1, 0] = abs(Z[1, 1]) / 2
        sol[0, 0] = 2 * Z[1, 0] / (2 * (((((Z[0, 0]**2 + Z[1, 0]**2)**0.5) - Z[0, 0]) / 2)**0.5))
        sol[1, 0] = -sol[0, 0]
        sol[2, 1] = 2 * (((Z[0, 0]**2 + Z[1, 0]**2)**0.5 - Z[0, 0]) / 2)**0.5
        sol[3, 1] = -sol[2, 1]
        Nsol = 2
    else:
        xK2 = 2 * Z[0, 0] - p
        if xK2 >= 0:
            xK = (xK2)**0.5
        else:
            return sol
        # Check xK > 0 (not four equal roots)
        if xK > 0: xL = q / (2 * xK)
        sqp = xK2 - 4 * (Z[0, 0] + xL)
        sqm = xK2 - 4 * (Z[0, 0] - xL)
        
        for i in range(0, 4):
            sol[i, 1] = 0
        
        if sqp >= 0 and sqm >= 0:
            sol[0, 0] = 0.5 * (-xK - (sqm)**0.5)
            sol[1, 0] = 0.5 * (-xK + (sqm)**0.5)
            sol[2, 0] = 0.5 * (xK - (sqp)**0.5)
            sol[3, 0] = 0.5 * (xK + (sqp)**0.5)
            Nsol = 4
        elif sqp >= 0 and sqm < 0 :
            sol[0, 0] = 0.5 * (xK - (sqp)**0.5)
            sol[1, 0] = 0.5 * (xK + (sqp)**0.5)
            sol[2, 0] = -0.5 * xK
            sol[3, 0] = -0.5 * xK
            sol[2, 1] = (-0.25 * sqm)**0.5
            sol[3, 1] = -(-0.25 * sqm)**0.5
            Nsol = 2
        elif sqp < 0 and sqm >= 0 :
            sol[0, 0] = 0.5 * (-xK - (sqm)**0.5)
            sol[1, 0] = 0.5 * (-xK + (sqm)**0.5)
            sol[2, 0] = 0.5 * xK
            sol[3, 0] = 0.5 * xK
            sol[2, 1] = (-0.25 * sqp)**0.5
            sol[3, 1] = -(-0.25 * sqp)**0.5
            Nsol = 2
        elif sqp < 0 and sqm < 0 :
            sol[0, 0] = -0.5 * xK
            sol[1, 0] = -0.5 * xK
            sol[0, 1] = (-0.25 * sqm)**0.5
            sol[1, 1] = -(-0.25 * sqm)**0.5
            sol[2, 0] = 0.5 * xK
            sol[3, 0] = 0.5 * xK
            sol[2, 1] = (-0.25 * sqp)**0.5
            sol[3, 1] = -(-0.25 * sqp)**0.5
            Nsol = 0
    
    for i in range(0, 4):
        sol[i, 0] = sol[i, 0] - B / (4 * A)

    sol[4, 0] = Nsol
    sol[4, 1] = 4 - Nsol


    if CheckError == True :
        rcoeff = np.zeros(5)
        if Inc_power:
            rcoeff = np.flip(coeff)
        for i in range(0, 4):
            Checkx = sol[i, :]
            res = np.zeros(2)
            res = py_PolyValC(Checkx, rcoeff)
            if abs(res[0]) > sol[5, 0] or  abs(res[1]) > sol[5, 1] : 
                sol[5, :] = np.abs(res[:])
        
    # Return the results as a row or column, depending on the value of Row_out
    if Row_out == False :
        return sol
    return np.transpose(sol)



@xl_func 
@xl_arg("coeff", "numpy_array", ndim= 1)
@xl_arg('n', 'int')  
def py_TimePolyRoots(coeff, n = 10000):
    stime = time.perf_counter()
    for i in range(0, n):
        Z = i+1.0
        coeff[0] = Z/1000
        rtna =py_Quartic(coeff, True, True, False)
    time1 = time.perf_counter() - stime

    stime = time.perf_counter()
    for i in range(0, n):
        Z = i+1.0
        coeff[0] = Z/1000
        rtna =py_CubicC(coeff, True, True)
    time2 = time.perf_counter() - stime

    stime = time.perf_counter()
    for i in range(0, n):
        Z = i+1.0
        coeff[0] = Z/1000
        rtna =py_Cubic(coeff, True, True)
    time3 = time.perf_counter() - stime

    stime = time.perf_counter()
    for i in range(0, n):
        coeff[0] = i/1000
        rtna =py_CubicT(coeff, True, True)
    time4 = time.perf_counter() - stime

    stime = time.perf_counter()
    for i in range(0, n):
        coeff[0] = i/1000
        rtna =py_PolyRoots(coeff)
    time5 = time.perf_counter() - stime

    stime = time.perf_counter()
    for i in range(0, n):
        coeff[0] = i/1000
        rtna =py_PolyRoots2(coeff)
    time6 = time.perf_counter() - stime
    return [[time1, time2, time3, time4, time5, time6]]
    
@xl_func 
@xl_arg("coeff", "numpy_array", ndim= 2)
@xl_arg('n', 'int')  
def py_TimePolyVal(coeff, n = 10000):
    stime = time.perf_counter()
    coeff = coeff[0,:]
    for i in range(0, n):
        x = i*1.0
        rtna =py_PolyVal(x, coeff, True)
    time1 = time.perf_counter() - stime

    
    stime = time.perf_counter()
    x = np.array([0.])
    for i in range(0, n):
        x[0] = i*1.0
        rtna =py_PolyValC(x, coeff, True)
    time2 = time.perf_counter() - stime


    stime = time.perf_counter()
    xa = np.zeros((n,1))
    xa[:,0] = range(0, n)
    rtna =py_PolyValA(xa, coeff, True)
    time3 = time.perf_counter() - stime

    return [[time1, time2, time3]]


@xl_func( category="py-Maths", help_topic="http://docs.scipy.org/doc/numpy/reference/generated/numpy.polynomial.polynomial.polyval")
@xl_arg("x", "numpy_array", ndim= 2)
@xl_arg("c", "numpy_array", ndim= 1)
@xl_arg("Inc_power", 'bool')
@xl_arg("xAxis", 'int')
@xl_return('numpy_array', ndim=1)
def py_PolyValA(x, c, Inc_power = False, xAxis = 0):
    """
    Evaluate the polynomial function: a x^n + b x^(n-1) ... + y x + z
    x: A 1D or 2D range with real or complex x values
    c: a 1D range of function coefficients.
    Inc_power: Optional, default False = coefficents listed in order of descending powers of x
    xAxis:  Optional, default 0 = x values in rows, 1 = x values in columns (only used if x is 2D)
    """
    p = poly.Polynomial(c)
    if Inc_power == False:
        c = np.flip(c, xAxis)
    
    cAxis = 1-xAxis
    if x.shape[cAxis] > 1:
        rows = x.shape[xAxis]
        xc = py_FloatA2Complex(x, xAxis)
        rtn = p.__call__(xc)
        v = py_Complex2FloatA(rtn, xAxis)
    else:
        v = p.__call__(x)
    
    return v 

@xl_func(category="py-Maths", help_topic="http://docs.scipy.org/doc/numpy/reference/generated/numpy.polynomial.polynomial.polyval")
@xl_arg("x", "float")
@xl_arg("CoeffA", "numpy_array", ndim= 1)
@xl_arg("Inc_power", "bool")
#  @njit
def py_PolyVal(x, CoeffA, Inc_power = False):
    """
    Evaluate the polynomial function: a x^n + b x^(n-1) ... + y x + z
    x: A single value or cell, or a 2 column range with real and imaginary parts of a complex number
    CoeffA: Row or column of function coefficients
    Inc_power: Optional, default False = coefficents listed in order of descending powers of x
    """
    if Inc_power == False:
        CoeffA = np.flip(CoeffA)
    y = 0.  
    for i in range(len(CoeffA)):
        y = (x**i) * CoeffA[i] + y 
    return y

@xl_func(category="py-Maths", help_topic="http://docs.scipy.org/doc/numpy/reference/generated/numpy.polynomial.polynomial.polyval")
@xl_arg("x", "numpy_array", ndim= 1)
@xl_arg("CoeffA", "numpy_array")
@xl_arg("Inc_power", "bool")
# @xl_arg("ComplexAxis", "int")
@xl_return('numpy_row')
#  @njit
def py_PolyValC(x, CoeffA, Inc_power = False):
    """
    Evaluate the polynomial function: a x^n + b x^(n-1) ... + y x + z
    x: A single value or cell, or a 2 row or column range with real and imaginary parts of a complex number
    CoeffA: Array of function coefficients with complex values defined in 2 columns or rows
    Inc_power: Optional, default False = coefficents listed in order of descending powers of x
    """
    if len(CoeffA.shape) > 1:
        rows, cols = CoeffA.shape
        if cols > rows: CoeffA = CoeffA.T
    if Inc_power == False:
        CoeffA = np.flip(CoeffA)
    xc = x[0] + 0j 
    reala = CoeffA[:,0]
    try:        
        imaga = CoeffA[:,1]
    except:
        imaga = np.zeros(len(reala))
    CompA = reala + 1j * imaga
    if x.shape[0] > 1:
        xc += 0 +1j*x[1]
        if len(CompA) > 0:
            cv = poly.polyval(xc, CompA)
            v = np.zeros(2)
            v[0] = cv.real
            v[1] = cv.imag
        else:
            y = poly.polyval(xc, CoeffA)
            v = np.array([y]).view(np.float64)
        return v
    else:
        y = poly.polyval(x, CoeffA) 
    return np.array([y])


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.polynomial.polynomial.polyfromroots") 
@xl_arg("roots", "numpy_array", ndim= 1)
@xl_return('numpy_array', ndim=2) 
def py_PolyFromRoots(roots):
    rtna = poly.polyfromroots(roots)
    return rtna

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.polynomial.polynomial.polyfit")
@xl_arg("x", "numpy_array", ndim=1)
@xl_arg("y", "numpy_array", ndim = 1)
@xl_arg("deg", "numpy_array<int>", ndim = 1)
@xl_arg("out", 'int')
@xl_arg("rcond", 'bool')
@xl_arg("full", 'bool')
@xl_arg("w", 'bool')
@xl_return('numpy_row<var>')  
def py_PolyFit(x, y, deg, out, rcond = None, full = None, w = None):
    if deg.shape[0]==1: deg = deg[0]
    if out == 0:
        if full:
            res, stat = poly.polyfit(x, y, deg, rcond, full, w)
        else:
            res = poly.polyfit(x, y, deg, rcond, full, w)
        return np.array([res])
    else:
        full = True
        res, stat = poly.polyfit(x, y, deg, rcond, full, w)
        if type(stat[out]) == np.ndarray:
            return stat[out]
        else:
            return np.array([stat[out]])


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.polynomial.polynomial.polyder")
@xl_arg("c", "numpy_array", ndim= 1)
@xl_arg('m','int')
@xl_return('numpy_array', ndim=2)
def py_PolyDer(c, m=1):
    return np.array([poly.polyder(c, m)])

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.polynomial.polynomial.polyint")
@xl_arg("c", "numpy_array", ndim= 1)
@xl_arg('m','int')
@xl_return('numpy_array', ndim=2)
def py_PolyInt(c, m=1):
    return np.array([poly.polyint(c, m)])

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.polyadd")
@xl_arg("c_1", "numpy_array", ndim= 1)
@xl_arg("c_2", "numpy_array", ndim= 1)
@xl_return('numpy_array', ndim=2)
def py_PolyAdd(c_1, c_2):
    """
    Sum of two polynomials, c1 and c2
    c_1: Coefficients for polynomial c1; single column or row
    c_2: Coefficients for polynomial c2; single column or row
    """
    return np.array([poly.polyadd(c_1, c_2)])

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.polysub")
@xl_arg("c_1", "numpy_array", ndim= 1)
@xl_arg("c_2", "numpy_array", ndim= 1)
@xl_return('numpy_array', ndim=2)
def py_PolySub(c_1, c_2):
    """
    Difference of two polynomials, given two polynomials c1 and c2, returns c1 - c2
    c_1: Coefficients for polynomial c1; single column or row
    c_2: Coefficients for polynomial c2; single column or row
    """
    return np.array([poly.polysub(c_1, c_2)])

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.polymul")
@xl_arg("c1", "numpy_array", ndim= 1)
@xl_arg("c2", "numpy_array", ndim= 1)
@xl_return('numpy_array', ndim=2)
def py_PolyMul(c1, c2):
    return np.array([poly.polymul(c1, c2)])

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.polydiv") 
@xl_arg("c1", "numpy_array", ndim= 1)
@xl_arg("c2", "numpy_array", ndim= 1)
@xl_arg('out','int')
@xl_return('numpy_array', ndim=2)
def py_PolyDiv(c1, c2, out):
    q, r = poly.polydiv(c1, c2)
    return np.array([[q, r][out]])

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.polypow") 
@xl_arg("c", "numpy_array", ndim= 1)
@xl_arg('pow','int')
@xl_return('numpy_array', ndim=2)
def py_PolyPow(c, pow):
    return np.array([poly.polypow(c, pow)])

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.polynomial.polynomial.polycompanion") 
@xl_arg("c", "numpy_array", ndim= 1)
@xl_return('numpy_array', ndim=2)
def py_PolyCompanion(c):
    return poly.polycompanion(c)

@xl_func( category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.arange")
@xl_arg('rtn_cache', 'bool')
@xl_return('union<var, object>')
def py_arange(startnum, stopnum, step, rtn_cache = False, dtype = None):
    res = np.arange(startnum, stopnum, step, dtype)
    if rtn_cache:
        return res
    else:
        to_var = get_type_converter('numpy_array', 'var')
        return to_var(res)

@xl_func( category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.arange")
@xl_return('object')
def py_arange_o(startnum, stopnum, step, dtype):
    return np.arange(startnum, stopnum, step, dtype)

@xl_func( category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.arange") 
@xl_arg('startnum', 'int')
@xl_arg('stopnum', 'int')
@xl_arg('step', 'int')
@xl_return('numpy_array', ndim=2)
def py_int_arange(startnum, stopnum, step):
    return np.arange(startnum, stopnum, step)

@xl_func( category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.reshape") 
@xl_arg('a', 'numpy_array')
@xl_arg('rows', 'int')
@xl_arg('cols', 'int')
@xl_arg('order', 'str')
@xl_return('numpy_array', ndim=2)
def py_reshape(a, rows, cols=-1, order='C'):
    """
    Gives a new shape to an array without changing its data.
    """
    shape = [rows, cols]
    return np.reshape(a, shape, order)


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.linspace")
@xl_arg('startnum', 'float')
@xl_arg('stopnum', 'float')
@xl_arg('num', 'int')
@xl_arg('endpoint', 'bool')
@xl_arg('retstep', 'bool')
@xl_arg('rtn_cache', 'bool')
@xl_arg('dtype', 'str')
@xl_arg('axis', 'int')
@xl_return('union<var, object>')
def py_linspace(startnum, stopnum, num = None, endpoint = None, retstep = None, rtn_cache = False, dtype = None, axis = 0):
    """
Return evenly spaced numbers over a specified interval.
    :param start:        The starting value of the sequence.
    :param stop:        The end value of the sequence, unless `endpoint` is set to False. In that case, the sequence consists of all but the last of ``num + 1`` evenly spaced samples, so that `stop` is excluded.  Note that the step size changes when `endpoint` is False.
    :param num:        Number of samples to generate. Default is 50. Must be non-negative.
    :param endpoint:        If True, `stop` is the last sample. Otherwise, it is not included. Default is True.
    :param retstep:        If True, return (`samples`, `step`), where `step` is the spacing between samples.
    :param rtn_cache:        If True, return the result as a cached numpy array.  If False, convert the result to a pyxll variable before returning.
    :param dtype:        The type of the output array.  If `dtype` is not given, infer the data type from the other input arguments.
    :param axis:        The axis in the result to store the samples.  Relevant only if start or stop are array-like.  By default (0), the samples will be along a new axis inserted at the beginning. Use -1 to get an axis at the end.
    """
    try:
        axis = int(axis)
    except:
        pass
    kwargs = {'num': num, 'endpoint': endpoint, 'retstep': retstep, 'dtype': dtype, 'axis': axis}
    kwargs = {k:v for k,v in kwargs.items() if v is not None}
    res = np.linspace(startnum, stopnum, **kwargs)
    if rtn_cache:
        return res
    else:
        to_var = get_type_converter('numpy_array', 'var')
        res = to_var(res)
        return res


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.linspace")
@xl_arg('startnum', 'numpy_array', ndim = 1)
@xl_arg('stopnum', 'numpy_array', ndim = 1)
@xl_arg('num', 'int')
@xl_arg('endpoint', 'bool')
@xl_arg('retstep', 'bool')
@xl_arg('dtype', 'str')
@xl_arg('axis', 'int')
@xl_return('object')
def py_linspace_o(startnum, stopnum, num = None, endpoint = None, retstep = None, dtype = None, axis = 0):
    """
Return evenly spaced numbers over a specified interval as pyxll object.
    :param start:        The starting value of the sequence.
    :param stop:        The end value of the sequence, unless `endpoint` is set to False. In that case, the sequence consists of all but the last of ``num + 1`` evenly spaced samples, so that `stop` is excluded.  Note that the step size changes when `endpoint` is False.
    :param num:        Number of samples to generate. Default is 50. Must be non-negative.
    :param endpoint:        If True, `stop` is the last sample. Otherwise, it is not included. Default is True.
    :param retstep:        If True, return (`samples`, `step`), where `step` is the spacing between samples.
    :param dtype:        The type of the output array.  If `dtype` is not given, infer the data type from the other input arguments.
    :param axis:        The axis in the result to store the samples.  Relevant only if start or stop are array-like.  By default (0), the samples will be along a new axis inserted at the beginning. Use -1 to get an axis at the end.
    """
    res = py_linspace(startnum, stopnum, num, endpoint, retstep, True, dtype, axis)
    return res

# @xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.logspace")
# @xl_arg('num', 'int')
# @xl_arg('base', 'float')
# @xl_return('numpy_array', ndim=2) 
# def py_logspace(startnum, stopnum, num=50, endpoint=None, base=10, dtype = None):
#     return np.logspace(startnum, stopnum, num, endpoint, base, dtype)
   

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.flip")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('axis', 'int')
@xl_return('numpy_array', ndim=2)
def py_flip(x, axis = 0):
    return np.flip(x, axis)


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.array")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim=2)
def py_distn(x,  y):
    return np.array([la.norm(x-y)])
    
@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.array")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim=2)
def py_diste(x, y):
    x_min_y = x-y
    return np.array([np.sqrt(np.einsum('ij, ij->i',x_min_y, x_min_y))])
    
@xl_func
@xl_arg('vals', 'var[]')
def py_dtypes(vals):
    dtypes =[]
    for val in vals:
        dtypes.append(str(type(val)))
    return dtypes

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.complex")
@xl_arg('vals', 'numpy_array<var>',ndim=2)
@xl_return("numpy_column<var>")
def py_complex(vals):
    """
    Converts Excel pair of values or string to Python Complex; return as string
    """
    nvals = len(vals)
    rtn =np.zeros(nvals, dtype = object)
    for i in range(0, len(vals)):
        val = vals[i,0]
        if type(val) == str:
            val = val.replace('i', 'j')
            rtn[i] = str(complex(val))[1:-1]
        else:
            if vals.shape[1] > 1:
                rtn[i] = str(complex(val, vals[i,1]))[1:-1]
            else:
                rtn[i] = str(complex(val, 0))[1:-1]
    return rtn

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.cross")
@xl_arg('a', 'numpy_array', ndim=2)
@xl_arg('b', 'numpy_array', ndim=2)
@xl_arg('axisa', 'int')
@xl_arg('axisb', 'int')
@xl_arg('axisc', 'int')
@xl_arg('axis', 'int')
@xl_return('numpy_column')
def py_cross(a, b, axisa = -1, axisb = -1, axisc = -1, axis = None):
    rtn = np.cross(a, b, axisa, axisb, axisc, axis)
    return rtn

# Add help links from here
@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.dot")
@xl_arg('a', 'numpy_array', ndim=2)
@xl_arg('b', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim=2)
def py_dot(a, b):
    return np.dot(a, b)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.sort")
@xl_arg('a', 'numpy_array', ndim=2)
@xl_arg('axis', 'int')
@xl_return('numpy_array', ndim = 2)
def py_npsort(a, axis = None, reverse = False, kind = 'q', order = None):
    if reverse:
        return np.sort(a, axis, kind, order)[::-1]
    else:
        return np.sort(a, axis, kind, order)


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.lexsort")
@xl_arg('srange', 'numpy_array', ndim=2)
@xl_arg('scols', 'numpy_array<int>', ndim=1)
def py_sortt(srange, scols, reverse = False):
    if type(scols) != np.ndarray: scols = np.array(scols)
    scols = scols[::-1]
    keys = srange[:, scols].T
    index = np.lexsort(keys)
    if reverse: 
        srange[:,:] = srange[index, :][::-1]
    else:
        srange[:,:] = srange[index, :]
    return srange

@xl_func
@xl_arg('srange', 'numpy_array', ndim=2)
@xl_arg('scols', 'numpy_array<int>', ndim=1)
def test_sortt(srange, scols, reverse = False):
    res = py_sortt(srange, scols, reverse)
    return srange


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.lexsort")
@xl_arg('srange', 'numpy_array', ndim=2)
@xl_arg('scols', 'numpy_array<int>', ndim=1)
def py_sorti(srange, scols, reverse = False):
    """
    Use lexsort to sort range then append index values
    """
    if type(scols) != np.ndarray: scols = np.array(scols)
    scols = scols[::-1]
    keys = srange[:, scols].T
    index = np.lexsort(keys)
    if reverse: 
        rtna = srange[index, :][::-1]
    else:
        rtna = srange[index, :]
    rtna = np.column_stack((rtna, index))
    return rtna


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.lexsort")
@xl_arg('srange', 'numpy_array', ndim=2)
@xl_arg('scols', 'numpy_array<int>', ndim=1)
def py_lexsort(srange, scols, reverse =  False):
    scols = scols[::-1]
    keys = srange[:, scols].T
    if reverse:
        return np.lexsort(keys)[::-1].reshape(-1,1)
    else:
        return np.lexsort(keys).reshape(-1,1)

    
    
@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.argsort")
@xl_arg('a', 'numpy_array', ndim=2)
@xl_arg('axis', 'int')
@xl_return('numpy_array')
def py_argsort(a, axis = None, kind = 'quicksort', order = None):
    return np.argsort(a, axis, kind, order)


@xl_func
@xl_arg('a', 'numpy_array', ndim=2)
def py_msort(a):
    return np.sort(a, axis = 0)


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.sort_complex")
@xl_arg('a', 'numpy_array', ndim=2)
def py_sort_complex(a):
    c = a[:,0] + 1j*a[:,1]
    c = np.sort_complex(c)
    a[:,0] = c.real
    a[:,1] = c.imag
    return a

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.partition")
@xl_arg('a', 'numpy_array', ndim=2)
@xl_arg('kth', 'numpy_array<int>', ndim = 1)
@xl_arg('axis', 'int')
def py_partition(a, kth, axis = -1, kind = 'introselect', order = None):
    return np.partition(a, kth, axis, kind, order)


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.argpartition")
@xl_arg('a', 'numpy_array', ndim=2)
@xl_arg('kth', 'numpy_array<int>', ndim = 1)
@xl_arg('axis', 'int')
def py_argpartition(a, kth, axis = -1, kind = 'introselect', order = None):
    return np.argpartition(a, kth, axis, kind, order)

@xl_func(category="py-Maths", help_topic="https://docs.python.org/3/library/functions.html#sorted")
@xl_arg('srange', 'numpy_array', ndim=2)
@xl_arg('scols', 'numpy_array<int>', ndim=1)
@xl_arg('rev', 'bool')
# @xl_return('numpy_array', ndim = 2)
def py_sort(srange, scols, rev = False):
    scols = (scols - 1)
    rtna = sorted(srange, key = op.itemgetter(*scols), reverse = rev)
    return rtna


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.concatenate")
@xl_arg('range1', 'numpy_array', ndim=2)
@xl_arg('range2', 'numpy_array', ndim=2)
@xl_arg('axis', 'int')
def py_concat(range1, range2, axis = 0):
    return np.concatenate((range1, range2), axis)


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.hstack")
@xl_arg('range1', 'numpy_array', ndim=2)
@xl_arg('range2', 'numpy_array', ndim=2)
def py_hstack(range1, range2):
    return np.hstack((range1, range2))

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.vstack")
@xl_arg('range1', 'numpy_array', ndim=2)
@xl_arg('range2', 'numpy_array', ndim=2)
def py_vstack(range1, range2):
    return np.vstack((range1, range2))


@xl_func
@xl_arg('array1', 'numpy_array')
@xl_arg('axis', 'int')
@xl_return('numpy_array')
def py_ReverseA(array1, axis = None):
    ndims = len(array1.shape)
    if ndims == 1:
        return array1[::-1]
    else:
        if axis == None:
            axis = 0
            if array1.shape[1] > array1.shape[0]: axis = 1
        if axis == 0:
            return array1[::-1,:]
        else:
            return array1[:, ::-1]

@xl_func
@xl_arg('array1', 'numpy_array', ndim = 2)
@xl_arg('axis', 'int')
@xl_return('var')
def py_FloatA2Complex(array1, axis = None):
    rows, cols = array1.shape
    if axis == None:
        if rows > 2 or rows >= cols:
            axis = 0
        else:
            axis = 1
    if axis == 0:
        complexa = np.zeros(rows, dtype=np.complex128)
        if cols > 1:
            complexa[:] = array1[:, 0] +1j*array1[:, 1]
        else:
            complexa[:] = array1[:, 0] +1j*np.zeros(rows)
    else:
        complexa = np.zeros(cols, dtype=np.complex128)
        if rows > 1:
            complexa[:] = array1[0, :] +1j*array1[1, :]
        else:
            complexa[:] = array1[0, :] +1j*np.zeros(cols)
    return complexa


@xl_func
@xl_arg('array1', 'var')
@xl_arg('axis', 'int')
@xl_return('numpy_array')
def py_Complex2FloatA(array1, axis = 0):
    rtn = np.array([array1.real, array1.imag])
    if axis == 0: rtn = np.transpose(rtn)
    return rtn 

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.add")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_add(x, y):
    return np.add(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.subtract")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_subtract(x, y):
    return np.subtract(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.multiply")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_multiply(x, y):
    return np.multiply(x, y)    

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.divide")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_divide(x, y):
    return np.divide(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.logaddexp")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_logaddexp(x, y):
    return np.logaddexp(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.logaddexp2")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_logaddexp2(x, y):
    return np.logaddexp2(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.true_divide")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_true_divide(x, y):
    return np.true_divide(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.floor_divide")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_floor_divide(x, y):
    return np.floor_divide(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.negative")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_negative(x):
    return np.negative(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.positive")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_positive(x):
    return np.positive(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.power")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_power(x, y):
    return np.power(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.remainder")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_remainder(x, y):
    return np.remainder(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.mod")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_mod(x, y):
    return np.mod(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.fmod")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_fmod(x, y):
    return np.fmod(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.!0")
@xl_arg('x', 'numpy_array', ndim=1)
@xl_arg('y', 'numpy_array', ndim=1)
@xl_return('numpy_array', ndim = 2)
def py_divmod(x, y):
    rtn = np.divmod(x, y)
    return np.transpose(np.array(rtn))

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.fabs")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_fabs(x):
    return np.fabs(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.rint")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_rint(x):
    return np.rint(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.sign")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_sign(x):
    return np.sign(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.heaviside")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_heaviside(x, y):
    return np.heaviside(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.conj")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_conj(x):
    return np.conj(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.exp")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_exp(x):
    return np.exp(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.exp2")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_exp2(x):
    return np.exp2(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.log")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_log(x):
    return np.log(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.log2")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_log2(x):
    return np.log2(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.log10")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_log10(x):
    return np.log10(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.expm1")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_expm1(x):
    return np.expm1(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.log1p")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_log1p(x):
    return np.log1p(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.sqrt")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_sqrt(x):
    return np.sqrt(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.square")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_square(x):
    return np.square(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.cbrt")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_cbrt(x):
    return np.cbrt(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.reciprocal")
@xl_return('numpy_array', ndim = 2)
def py_reciprocal(x):
    return np.reciprocal(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.sin")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_sin(x):
    return np.sin(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.cos")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_cos(x):
    return np.cos(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.tan")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_tan(x):
    return np.tan(x)

@xl_func( category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.arcsin")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_arcsin(x):
    return np.arcsin(x)

@xl_func( category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.arccos")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_arccos(x):
    return np.arccos(x)

@xl_func( category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.arctan")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_arctan(x):
    return np.arctan(x)

@xl_func( category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.arctan2")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_arctan2(x, y):
    return np.arctan2(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.hypot")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_hypot(x, y):
    return np.hypot(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.sinh")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_sinh(x):
    return np.sinh(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.cosh")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_cosh(x):
    return np.cosh(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.tanh")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_tanh(x):
    return np.tanh(x)

@xl_func( category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.arcsinh")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_arcsinh(x):
    return np.arcsinh(x)

@xl_func( category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.arccosh")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_arccosh(x):
    return np.arccosh(x)

@xl_func( category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.arctanh")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_arctanh(x):
    return np.arctanh(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.deg2rad")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_deg2rad(x):
    return np.deg2rad(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.rad2deg")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_rad2deg(x):
    return np.rad2deg(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.isfinite")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_isfinite(x):
    return np.isfinite(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.isinf")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_isinf(x):
    return np.isinf(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.isnan")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_isnan(x):
    return np.isnan(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.isnat")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_isnat(x):
    x = np.array(x, dtype = np.datetime64)
    return np.isnat(x)


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.absolute")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_abs(x):
    return np.abs(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.signbit")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_signbit(x):
    return np.signbit(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.copysign")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_copysign(x, y):
    return np.copysign(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.nextafter")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_nextafter(x, y):
    return np.nextafter(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.spacing")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_spacing(x):
    return np.spacing(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.modf")
@xl_arg('x', 'numpy_array', ndim=1)
@xl_return('numpy_array', ndim = 2)
def py_modf(x):
    rows = x.shape[0]
    rtn = np.empty((rows,2))
    res= np.modf(x)
    rtn[:,0] = res[0]
    rtn[:,1] = res[1]
    return rtn 

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.ldexp")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('y', 'numpy_array<int>', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_ldexp(x, y):
    return np.ldexp(x, y)

@xl_func(category="py-Maths", help_topic="https://numpy.org/devdocs/reference/generated/numpy.frexp")
@xl_arg('x', 'numpy_array', ndim=1)
@xl_return('numpy_array', ndim = 2)
def py_frexp(x):
    rows = x.shape[0]
    rtn = np.empty((rows,2))
    res = np.frexp(x)
    rtn[:,0] = res[0]
    rtn[:,1] = res[1]
    return rtn


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.floor")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_floor(x):
    return np.floor(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.ceil")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_ceil(x):
    return np.ceil(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.trunc")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_trunc(x):
    return np.trunc(x)

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.cov")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_return('numpy_array', ndim = 2)
def py_cov(x):
    return np.cov(*x)


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.linalg.norm")
@xl_arg('x', 'numpy_array', ndim=2)
@xl_arg('ord', 'int')
@xl_arg('axis', 'int')
@xl_arg('keepdims', 'bool')
@xl_return('numpy_array', ndim = 2)
def py_npnorm(x, ord = None, axis = None, keepdims = False):
    return la.norm(x, ord, axis, keepdims)


@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.logspace")
@xl_arg('start', 'numpy_array', ndim=1)
@xl_arg('stopnum', 'numpy_array', ndim=1)
@xl_arg('num', 'int')
@xl_arg('endpoint', 'bool')
@xl_arg('base', 'numpy_array', ndim=1)
@xl_arg('transpose', 'bool')
@xl_return('numpy_array', ndim = 2)
def py_logspace(start, stopnum, num = None, endpoint = None, base = None, transpose = False):
    rtna = np.logspace(start, stopnum, num, endpoint, base)
    if transpose:
        return rtna.reshape(-1,1)
    else:
        return rtna

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.geomspace")
@xl_arg('start', 'numpy_array', ndim=1)
@xl_arg('stopnum', 'numpy_array', ndim=1)
@xl_arg('num', 'int')
@xl_arg('endpoint', 'bool')
@xl_arg('dtype', 'str')
@xl_arg('transpose', 'bool')
@xl_return('numpy_array', ndim = 2)
def py_geomspace(start, stopnum, num = None, endpoint = None, dtype = None, transpose = False):
    rtna = np.geomspace(start, stopnum, num, endpoint, dtype)
    if transpose:
        return rtna.reshape(-1,1)
    else:
        return rtna

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.meshgrid")
@xl_arg('x', 'numpy_array', ndim=1)
@xl_arg('y', 'numpy_array', ndim=1)
@xl_arg('out', 'int')
@xl_return('numpy_array', ndim = 2)
def py_meshgrid(x, y, out):
    if out < 2:
        return np.meshgrid(x, y)[out]
    else:
        xg, yg = np.meshgrid(x, y)
        if out == 2:
            return np.hstack([xg, yg])
        else:
            return np.vstack([xg, yg])


@xl_func
@xl_arg('n', 'str')
@xl_return('str')
def factorization(n, rtntime = 0):
    n = int(n)
    factors = []
    if rtntime > 0: stime = time.perf_counter()
    def get_factor(n):
        x_fixed = 2
        cycle_size = 2
        x = 2
        factor = 1

        while factor == 1:
            for count in range(cycle_size):
                if factor > 1: break
                x = (x * x + 1) % n
                factor = gcd(x - x_fixed, n)

            cycle_size *= 2
            x_fixed = x

        return factor

    while n > 1:
        next = get_factor(n)
        factors.append(next)
        n //= next
    if rtntime > 0: factors.append(time.perf_counter()-stime)
    return factors

@xl_func
@xl_arg('n1', 'str')
@xl_arg('n2', 'str')
@xl_return('str')
def py_gcd(n1, n2):
    n1 = int(n1)
    n2 = int(n2)
    return gcd(n1, n2)

@xl_func
@xl_arg('n', 'str')
@xl_arg('div', 'str')
@xl_return('str')
def int_mod(n, div):
    n = int(n)
    div = int(div)
    return n % div

@xl_func
@xl_arg('n', 'str')
@xl_arg('div', 'str')
@xl_return('str')
def int_floor(n, div):
    n = int(n)
    div = int(div)
    return n // div

@xl_func
@xl_arg('n', 'str')
@xl_arg('div', 'str')
@xl_return('str')
def int_div(n, div):
    n = int(n)
    div = int(div)
    return (n / div)



@xl_func
@xl_arg('n1', 'str')
@xl_arg('n2', 'str')
@xl_return('str')
def int_mult(n1, n2):
    n1 = int(n1)
    n2 = int(n2)
    return int(n1 * n2)

@xl_func
@xl_arg('n1', 'str')
@xl_arg('n2', 'str')
@xl_return('str')
def int_add(n1, n2):
    n1 = int(n1)
    n2 = int(n2)
    return n1 + n2

@xl_func
@xl_arg('n1', 'str')
@xl_arg('n2', 'str')
@xl_return('str')
def int_subtract(n1, n2):
    n1 = int(n1)
    n2 = int(n2)
    return n1 - n2

@xl_func(category = "Scipy")
@xl_arg('Obj', 'object')
@xl_arg('start','int')
@xl_arg('end','int')
@xl_arg('asrow', 'bool')
@xl_return('numpy_array<var>', ndim = 2)   
def py_RtnRows(Obj, start=0, end = 0, asrow = True):
    """
Return a range of rows from a cache object
    """
    if end < 0:
        return np.array(Obj.shape)
    if end > 0 and end < start + 1: end = start+1
    rtntype = type(Obj[start])
    if end == 0:
        res = Obj[start:]
    else:
        res = Obj[start:end]

    if rtntype== np.ndarray:        
        return res
    else:    
        return np.array(res)

@xl_func(category = "Scipy")
@xl_arg('Obj', 'object')
@xl_arg('start','int')
@xl_arg('end','int')
@xl_arg('asrow', 'bool')
@xl_return('numpy_array', ndim = 2)   
def py_RtnRowsC(Obj, start=0, end = 0, asrow = True):
    """
Return a range of rows from a complex number cache object
    """
    if end < start + 1: end = start+1
    rtntype = type(Obj[start])
    
    return np.str(Obj)

    # if rtntype == tuple:
        # rtn = np.array(Obj[start:end])
    # elif rtntype== np.ndarray:        
        # rtn = Obj[start:end]
    # else:    
        # rtn = np.array(Obj[start:end])
    # for val in rtn:
        # val = str(val)
        
@xl_func(category = "Scipy")
@xl_arg('Obj', 'object')
@xl_arg('row','int')
@xl_return('numpy_row')   
def py_RtnRow(Obj, row):
    """
    Return a specified row from a cache object
    """
    rtntype = type(Obj[row])
    if rtntype== np.ndarray:        
        return Obj[row]
    else:
        if rtntype == tuple:
            return np.array(Obj[row])
        else:    
            return np.array([Obj[row]])

@xl_func(category = "Scipy")
@xl_arg('dict', 'dict')
@xl_arg('key','str')
@xl_return('var')   
def py_RtnItem(dict, key):
    """
    Return a specified item from a cached dictionary
    """
    rtntype = type(dict[key])
    if rtntype== np.ndarray:        
        return dict[key]
    else:
        if rtntype == tuple:
            return dict[key]
        else:    
            return [dict[key]]

        
@xl_func(category = "Scipy")
@xl_arg('Obj', 'object')
@xl_return('str')   
def py_RtnObjType(Obj):
    """
    Return the type of a cache object
    """
    return str(type(Obj))


@xl_func
@xl_arg('rngaddr', 'str')
@xl_return('obj')
def get_range(rngaddr):
    rngval = np.array(xl_app().Range(rngaddr).Value)
    return rngval

@xl_func
@xl_arg('rng', 'numpy_array')
@xl_return('obj')
def get_rangevals(rng):
    try:
        if rng.shape[1] == 1: 
            rng = rng[:,0]
        elif rng.shape[0] == 1:
            rng = rng[0,:]
    except:
        pass
    return rng

@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.where")
@xl_arg('dat', 'numpy_array')
@xl_arg('condition', 'str')
@xl_arg('limit', 'float')
@xl_arg('x')
@xl_arg('y')
@xl_return('numpy_array')
def py_Where(dat, condition, limit, x = None, y = None):
    """
    Allocate dat to categories, x or y, defined by condition and limit
    dat: Row or column of data
    condition: operator defining the condition; one of: <, <=, =, >=, >
    limit: Value defining the condition
    x: Optional String or value allocated where condition is true
    y: Optional String or value allocated where condition is false
    """
    match condition:
            case '<': cond = (dat < limit)
            case '<=': cond = (dat <= limit)
            case '=': cond = (dat == limit)
            case '>=': cond = (dat >= limit)
            case '>': cond = (dat > limit)
            case _: return 'Invalid comp'
    if x is None:
        return np.array(np.nonzero(cond))[0,:].T
    else:
        return np.where(cond, x,y)
        
@xl_func(category="py-Maths", help_topic="https://numpy.org/doc/stable/reference/generated/numpy.split")
@xl_arg('dat', 'numpy_array')
@xl_arg('sections', 'numpy_array<int>', ndim = 1)
@xl_arg('axis', 'int')
def py_Split(dat, sections, axis = 0):
    """
    Split an array into multiple sub-arrays
    dat: Data, 1 or 2D array
    sections: Integer or 1D array defining section limits
    axis: Optional, axis along which the array is split, default = 0
    """
    if len(sections) == 1: sections = int(sections[0])
    return np.split(dat, sections, axis)

