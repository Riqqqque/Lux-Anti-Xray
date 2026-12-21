; trail.calx append_cut. A valid record has six words. On a full
; path drop one record before appending. Reset is the length-zero case.
(declare-const n Int)
(declare-const j Int)
(define-fun domain () Bool (and (>= n 0) (<= n 24) (>= j 0) (< j 6)))
(define-fun kept () Int (ite (= n 24) (- (* n 6) 6) (* n 6)))
(define-fun wrong () Int (ite (> n 24) (- (* n 6) 6) (* n 6)))
(define-fun invalid ((k Int)) Bool
 (or (< k 0) (> (+ k 6) 144) (>= (+ k j) 144)
     (not (= (mod k 6) 0))
     (not (= (+ k 6) (* 6 (ite (< n 24) (+ n 1) 24))))))
(define-fun bad () Bool (invalid kept))
(define-fun control () Bool (invalid wrong))
